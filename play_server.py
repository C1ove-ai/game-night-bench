from __future__ import annotations

import argparse
import asyncio
import json
import random
import traceback
from datetime import datetime
from pathlib import Path

from aiohttp import web

import replay
from gnb.common import GameContext, Player
from gnb.human import HUMAN_ICON, HumanBridge, RouterLLM, make_human_model, spot_the_human
from gnb.llm import LLMClient, MockLLM
from gnb.models import load_models
from gnb.registry import GAMES, catalog

ROOT = Path(__file__).resolve().parent
ASSETS = ROOT / "gnb" / "assets"
HIDDEN_KEYS = {"thought", "thoughts", "self_suspect", "cards", "merlin", "suggestion", "advice"}


def _strip(obj):
    if isinstance(obj, dict):
        return {k: _strip(v) for k, v in obj.items() if k not in HIDDEN_KEYS}
    if isinstance(obj, list):
        return [_strip(x) for x in obj]
    return obj


class Session:
    def __init__(self, game: str, human_name: str, opponents, router: RouterLLM, bridge: HumanBridge):
        self.game = game
        self.module = GAMES[game]
        self.router = router
        self.bridge = bridge
        self.status = "running"
        self.error = None
        self.result = None
        self.spot = None
        self.replay_url = None
        self.started = datetime.now()
        seated = opponents + [make_human_model(human_name)]
        random.shuffle(seated)
        self.players = [Player(seat=i + 1, model=m) for i, m in enumerate(seated)]
        self.human = next(p for p in self.players if p.model.id == "human")
        self.ctx = GameContext(llm=router, game_id=f"human-{game}-{self.started:%Y%m%d-%H%M%S}", temperature=0.7)
        self.task: asyncio.Task | None = None

    @property
    def finished(self) -> bool:
        return self.status in ("spotting", "finished", "crashed")

    def known_roles(self) -> dict[int, str]:
        h, ps = self.human, self.players
        if not h.role:
            return {}
        known = {}
        if self.game != "undercover":
            known[h.seat] = h.role
        if self.game == "codenames":
            known.update({p.seat: p.role for p in ps})
        elif self.game == "werewolf" and h.role == "Werewolf":
            known.update({p.seat: p.role for p in ps if p.role == "Werewolf"})
        elif self.game == "avalon" and h.team == "evil":
            known.update({p.seat: p.role for p in ps if p.team == "evil"})
        return known

    def visible_events(self) -> list[dict]:
        if self.finished:
            return self.ctx.events
        me = self.human.seat
        out = []
        for ev in self.ctx.events:
            if ev["t"] == "setup":
                continue
            vis = ev.get("visible_to")
            if vis is not None and me not in vis:
                continue
            e = _strip(ev)
            if ev["t"] == "board":
                e["private"] = {k: v for k, v in (ev.get("private") or {}).items() if int(k) == me}
            if ev["t"] in ("speech", "action") and ev.get("seat") == me:
                e["thought"] = ev.get("thought")
            out.append(e)
        return out

    def state(self) -> dict:
        dead = {ev["seat"]: ev.get("role") for ev in self.ctx.events if ev["t"] == "elimination"}
        known = {p.seat: p.role for p in self.players} if self.finished else self.known_roles()
        for s, r in dead.items():
            if r:
                known[s] = r
        players = [
            {
                "seat": p.seat,
                "label": p.label,
                "model_name": p.model.name,
                "icon": p.model.icon,
                "is_you": p is self.human,
                "alive": p.seat not in dead,
                "role": known.get(p.seat) or None,
                "thinking": p is not self.human and self.router.in_flight.get(p.model.id, 0) > 0,
            }
            for p in self.players
        ]
        return {
            "status": self.status,
            "game": self.game,
            "game_name": self.module.TITLE,
            "emoji": self.module.EMOJI,
            "game_id": self.ctx.game_id,
            "you": self.human.seat,
            "identity": self.module.identity(self.human, self.players),
            "rules": self.module.rules_text(),
            "players": players,
            "events": self.visible_events(),
            "pending": self.bridge.pending if self.status == "running" else None,
            "result": self.result,
            "spot": self.spot,
            "replay_url": self.replay_url,
            "error": self.error,
        }

    async def run(self):
        try:
            self.result = await self.module.play(self.ctx, self.players, random.Random())
            self.result = json.loads(json.dumps(self.result))
            self.status = "spotting"
            self.save()
            self.spot = await spot_the_human(self.router, self.players, self.ctx.events, self.module.TITLE)
            self.status = "finished"
        except asyncio.CancelledError:
            self.status, self.error = "crashed", "Game cancelled."
        except Exception as e:
            self.status, self.error = "crashed", f"{e!r}"
            traceback.print_exc()
        finally:
            self.save()

    def save(self):
        run_dir = ROOT / "runs" / self.ctx.game_id
        (run_dir / "games").mkdir(parents=True, exist_ok=True)
        path = run_dir / "games" / "game_001.json"
        rec = {
            "game": self.game,
            "game_id": self.ctx.game_id,
            "status": "ok" if self.result else self.status,
            "human_seat": self.human.seat,
            "players": [p.to_public() for p in self.players],
            **(self.result or {}),
            "spot_the_human": self.spot,
            "fallbacks": self.ctx.fallbacks,
            "errors": self.ctx.errors,
            "events": self.ctx.events,
            "calls": self.ctx.calls,
        }
        path.write_text(json.dumps(rec, ensure_ascii=False, indent=1), encoding="utf-8")
        if self.result:
            replay.export(path)
            self.replay_url = f"/replay/{self.ctx.game_id}"


class App:
    def __init__(self, mock: bool, config: str | None = None):
        self.mock = mock
        self.registry = load_models(config, allow_mock=mock)
        self.llm = MockLLM(random.randrange(10**6)) if mock else LLMClient(per_model_concurrency=3)
        self.session: Session | None = None

    async def index(self, request):
        return web.Response(text=(ASSETS / "play.html").read_text(encoding="utf-8"), content_type="text/html")

    async def render_js(self, request):
        return web.Response(
            text=(ASSETS / "render.js").read_text(encoding="utf-8"), content_type="application/javascript"
        )

    async def meta(self, request):
        icons = dict(replay.ICONS)
        icons["human"] = HUMAN_ICON
        return web.json_response(
            {
                "mock": self.mock,
                "games": catalog(),
                "icons": icons,
                "models": [{"id": m.id, "name": m.name, "icon": m.icon} for m in self.registry.values()],
            }
        )

    async def start(self, request):
        data = await request.json()
        if self.session and self.session.status == "running":
            return web.json_response({"ok": False, "error": "A game is already running."}, status=409)
        game, ids = data.get("game"), data.get("opponents") or []
        if game not in GAMES or len(ids) != 5 or len(set(ids)) != 5 or any(i not in self.registry for i in ids):
            return web.json_response(
                {"ok": False, "error": "Pick a game and exactly 5 different AI opponents."}, status=400
            )
        bridge = HumanBridge()
        self.session = Session(
            game,
            str(data.get("name") or "You")[:24],
            [self.registry[i] for i in ids],
            RouterLLM(self.llm, bridge),
            bridge,
        )
        self.session.task = asyncio.create_task(self.session.run())
        return web.json_response({"ok": True})

    async def state(self, request):
        return web.json_response(self.session.state() if self.session else {"status": "idle"})

    async def action(self, request):
        data = await request.json()
        ok = bool(self.session) and self.session.bridge.submit(data.get("id"), data.get("payload") or {})
        return web.json_response({"ok": ok})

    async def abort(self, request):
        if self.session and self.session.task and not self.session.task.done():
            self.session.bridge.cancel()
            self.session.task.cancel()
        return web.json_response({"ok": True})

    async def replay_page(self, request):
        path = ROOT / "runs" / request.match_info["gid"] / "games" / "game_001.replay.html"
        if not path.exists():
            raise web.HTTPNotFound()
        return web.Response(text=path.read_text(encoding="utf-8"), content_type="text/html")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--port", type=int, default=8777)
    ap.add_argument("--mock", action="store_true")
    ap.add_argument("--config", default=None, help="path to models.json")
    args = ap.parse_args()
    a = App(args.mock, args.config)
    app = web.Application()
    app.add_routes(
        [
            web.get("/", a.index),
            web.get("/render.js", a.render_js),
            web.get("/api/meta", a.meta),
            web.post("/api/start", a.start),
            web.get("/api/state", a.state),
            web.post("/api/action", a.action),
            web.post("/api/abort", a.abort),
            web.get("/replay/{gid}", a.replay_page),
        ]
    )
    print(f"Game Night Bench {'(MOCK) ' if args.mock else ''}-> http://127.0.0.1:{args.port}", flush=True)
    web.run_app(app, host="127.0.0.1", port=args.port, print=None)


if __name__ == "__main__":
    main()
