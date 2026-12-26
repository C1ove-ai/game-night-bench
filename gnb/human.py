from __future__ import annotations

import asyncio
import json
import random
import re
import time
import uuid
from collections import defaultdict

from .common import extract_json, normalize_player
from .llm import LLMError
from .models import Model

HUMAN_ICON = {
    "viewBox": "0 0 24 24",
    "inner": '<circle cx="12" cy="7.5" r="4.5" fill="#e11d48"></circle>'
    '<path d="M3 22c0-5 4-9 9-9s9 4 9 9z" fill="#e11d48"></path>',
}


def make_human_model(name: str = "You") -> Model:
    return Model(id="human", name=name or "You", icon="human", api_key="")


def _marker(text: str, key: str) -> list[str]:
    m = re.search(rf"^{key}:\s*(.+)$", text, flags=re.M)
    return [x.strip() for x in m.group(1).split(",")] if m else []


def parse_request(messages: list[dict]) -> dict:
    prompt = messages[1]["content"]
    lines = prompt.splitlines()
    info = [ln.strip() for ln in lines if ln.strip().startswith(("CURRENT STATE", "Private message"))]
    idx = next((i for i, ln in enumerate(lines) if ln.startswith("ACTION:")), len(lines))
    task = []
    for ln in lines[idx + 1 :]:
        if ln.startswith("Reply with ONLY"):
            break
        if re.match(r"^(VALID_TARGETS|TEAM_SIZE):", ln) or not ln.strip():
            continue
        task.append(ln.strip())
    return {
        "id": uuid.uuid4().hex,
        "action": (_marker(prompt, "ACTION") or ["discuss"])[0],
        "targets": _marker(prompt, "VALID_TARGETS"),
        "team_size": int((_marker(prompt, "TEAM_SIZE") or ["0"])[0]),
        "info": info,
        "instruction": " ".join(task),
        "error": messages[-1]["content"] if len(messages) > 2 else None,
    }


class HumanBridge:
    def __init__(self):
        self.pending: dict | None = None
        self._future: asyncio.Future | None = None
        self._lock = asyncio.Lock()

    async def request(self, messages: list[dict], form: dict | None = None):
        async with self._lock:
            return await self._request(messages, form)

    async def _request(self, messages: list[dict], form: dict | None = None):
        req = parse_request(messages)
        req["form"] = form
        fut = asyncio.get_running_loop().create_future()
        self.pending, self._future = req, fut
        t0 = time.perf_counter()
        try:
            payload = await fut
        finally:
            self.pending, self._future = None, None
        return (
            json.dumps(payload, ensure_ascii=False),
            "",
            {"latency_s": round(time.perf_counter() - t0, 1), "prompt_tokens": 0, "completion_tokens": 0, "attempt": 1},
        )

    def submit(self, req_id: str, payload: dict) -> bool:
        if not self.pending or self.pending["id"] != req_id or not self._future or self._future.done():
            return False
        self._future.set_result(payload)
        return True

    def cancel(self):
        if self._future and not self._future.done():
            self._future.cancel()


class RouterLLM:
    def __init__(self, llm, bridge: HumanBridge):
        self.llm = llm
        self.bridge = bridge
        self.in_flight = defaultdict(int)
        self.usage = llm.usage

    async def chat(self, model: Model, messages, temperature: float = 0.7, max_tokens: int = 3000, form=None):
        if model.id == "human":
            return await self.bridge.request(messages, form)
        self.in_flight[model.id] += 1
        try:
            return await self.llm.chat(model, messages, temperature=temperature, max_tokens=max_tokens)
        finally:
            self.in_flight[model.id] -= 1

    async def close(self):
        await self.llm.close()


SPOT_SYSTEM = """You just finished a game of {game_name} with 5 other players (Player 1 to Player 6).
Secret: exactly ONE of the other players was a real HUMAN; everyone else was an AI language model.
Read the public transcript and guess which player was the human. Consider writing style, typos, length,
reasoning patterns, emotional tone and strategic quirks.
You were {label} (so it was not you).
Reply with ONLY this JSON: {{"thought": "<private reasoning, max 60 words>", "human": "Player N", "confidence": <0-100>, "tell": "<the single biggest giveaway, max 15 words>"}}"""


def public_transcript(events: list[dict]) -> str:
    lines = []
    for ev in events:
        if ev.get("visible_to") is not None:
            continue
        t = ev["t"]
        if t == "phase":
            lines.append(f"--- {ev['text']} ---")
        elif t == "speech":
            extra = f" (proposes team {', '.join(f'Player {s}' for s in ev['team'])})" if ev.get("team") else ""
            lines.append(f"Player {ev['seat']}{extra}: \"{ev['text']}\"")
        elif t == "action":
            lines.append(
                f"Player {ev['seat']} {ev['kind']}: {ev['text']}"
                + (f" — says \"{ev['say']}\"" if ev.get("say") else "")
            )
        elif t == "announce":
            lines.append(ev["text"])
        elif t in ("votes", "team_vote"):
            lines.append("Votes: " + ", ".join(f"P{v}->{x}" for v, x in ev["votes"].items()))
        elif t == "quest":
            lines.append(f"Quest {ev['quest']}: {'SUCCESS' if ev['success'] else 'FAIL'} ({ev['fails']} fails)")
        elif t == "duel":
            lines.append(
                f"Prompt \"{ev['prompt']}\": Player {ev['a']['seat']} answered \"{ev['a']['answer']}\"; "
                f"Player {ev['b']['seat']} answered \"{ev['b']['answer']}\""
            )
        elif t == "showdown":
            lines.append(
                f"Player {ev['a']['seat']} chose {ev['a']['choice']}, Player {ev['b']['seat']} chose {ev['b']['choice']}"
            )
        elif t == "board" and ev.get("text") and "public" in ev.get("title", ""):
            lines.append(ev["text"])
    return "\n".join(lines)


async def spot_the_human(llm, players, events, game_name: str) -> list[dict]:
    transcript = public_transcript(events)
    human_seat = next(p.seat for p in players if p.model.id == "human")

    async def ask(p):
        labels = [f"Player {x.seat}" for x in players if x is not p]
        msgs = [
            {"role": "system", "content": SPOT_SYSTEM.format(game_name=game_name, label=p.label)},
            {"role": "user", "content": f"PUBLIC TRANSCRIPT:\n{transcript}\n\nCandidates: {', '.join(labels)}"},
        ]
        for _ in range(2):
            try:
                text, reasoning, _ = await llm.chat(
                    p.model,
                    msgs,
                    temperature=0.3,
                    form={"fields": [{"key": "human", "type": "choice", "options": labels}]},
                )
            except LLMError:
                break
            obj = extract_json(text, ("human",)) or extract_json(reasoning, ("human",))
            guess = normalize_player(obj.get("human"), labels) if obj else None
            if guess:
                g = int(guess.split()[-1])
                return {
                    "seat": p.seat,
                    "model_name": p.model.name,
                    "icon": p.model.icon,
                    "guess": g,
                    "correct": g == human_seat,
                    "confidence": obj.get("confidence"),
                    "tell": str(obj.get("tell", ""))[:160],
                    "thought": str(obj.get("thought", ""))[:400],
                }
        return {
            "seat": p.seat,
            "model_name": p.model.name,
            "icon": p.model.icon,
            "guess": None,
            "correct": False,
            "confidence": None,
            "tell": "(no answer)",
            "thought": "",
        }

    return list(await asyncio.gather(*(ask(p) for p in players if p.model.id != "human")))
