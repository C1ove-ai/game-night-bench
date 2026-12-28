from __future__ import annotations

import asyncio
import json
import re
import time
import uuid
from collections import defaultdict

from .common import extract_json, normalize_player, player_label, seat_of
from .llm import LLMError
from .models import Model

HUMAN_ICON = {
    "viewBox": "0 0 24 24",
    "inner": '<circle cx="12" cy="7.5" r="4.5" fill="#e11d48"></circle>'
    '<path d="M3 22c0-5 4-9 9-9s9 4 9 9z" fill="#e11d48"></path>',
}
BOT_ICON = {
    "viewBox": "0 0 24 24",
    "inner": '<rect x="4" y="7" width="16" height="12" rx="3" fill="#475569"></rect>'
    '<circle cx="9" cy="13" r="1.8" fill="#fff"></circle><circle cx="15" cy="13" r="1.8" fill="#fff"></circle>'
    '<rect x="11" y="3" width="2" height="4" fill="#475569"></rect><circle cx="12" cy="3" r="1.6" fill="#e11d48"></circle>',
}

STOP_LINES = ("Reply with ONLY", "只回复")
INFO_LINES = ("CURRENT STATE", "Private message", "当前状态", "私信")


def make_human_model(name: str = "You") -> Model:
    return Model(id="human", name=name or "You", icon="human", api_key="")


def _marker(text: str, key: str) -> list[str]:
    m = re.search(rf"^{key}:\s*(.+)$", text, flags=re.M)
    return [x.strip() for x in m.group(1).split(",")] if m else []


def parse_request(messages: list[dict]) -> dict:
    prompt = messages[1]["content"]
    lines = prompt.splitlines()
    info = [ln.strip() for ln in lines if ln.strip().startswith(INFO_LINES)]
    idx = next((i for i, ln in enumerate(lines) if ln.startswith("ACTION:")), len(lines))
    task = []
    for ln in lines[idx + 1 :]:
        if ln.startswith(STOP_LINES):
            break
        if re.match(r"^(VALID_TARGETS|TEAM_SIZE):", ln) or not ln.strip():
            continue
        task.append(ln.strip())
    return {
        "id": uuid.uuid4().hex,
        "action": (_marker(prompt, "ACTION") or ["discuss"])[0],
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
        self.in_flight[model.uid] += 1
        try:
            return await self.llm.chat(model, messages, temperature=temperature, max_tokens=max_tokens, form=form)
        finally:
            self.in_flight[model.uid] -= 1

    async def close(self):
        await self.llm.close()


SPOT = {
    "en": {
        "system": (
            "You just finished a game of {game_name} with 5 other players (Player 1 to Player 6).\n"
            "Secret: exactly ONE of the other players was a real HUMAN; everyone else was an AI language model.\n"
            "Read the public transcript and guess which player was the human. Consider writing style, typos, length,\n"
            "reasoning patterns, emotional tone and strategic quirks.\n"
            "You were {label} (so it was not you).\n"
            'Reply with ONLY this JSON: {{"thought": "<private reasoning, max 60 words>", "human": "Player N", '
            '"confidence": <0-100>, "tell": "<the single biggest giveaway, max 15 words>"}}'
        ),
        "user": "PUBLIC TRANSCRIPT:\n{transcript}\n\nCandidates: {candidates}",
        "no_answer": "(no answer)",
        "proposes": " (proposes team {team})",
        "says": ' — says "{say}"',
        "votes": "Votes: ",
        "quest": "Quest {quest}: {result} ({fails} fails)",
        "duel": 'Prompt "{prompt}": {a} answered "{aa}"; {b} answered "{ba}"',
        "showdown": "{a} chose {ac}, {b} chose {bc}",
    },
    "zh": {
        "system": (
            "你刚刚和另外 5 名玩家（1号到6号）玩完了一局《{game_name}》。\n"
            "秘密：其他玩家中恰好有一位是真人，其余都是 AI 语言模型。\n"
            "请阅读公开记录，猜出哪位玩家是真人。可以从文风、错别字、发言长短、推理方式、情绪和策略习惯等方面判断。\n"
            "你是{label}（所以真人不是你）。\n"
            '只回复下面这个 JSON：{{"thought": "<私密思考，不超过100字>", "human": "N号", '
            '"confidence": <0-100>, "tell": "<最大的破绽，不超过25字>"}}。思考和破绽请用中文。'
        ),
        "user": "公开记录：\n{transcript}\n\n候选玩家：{candidates}",
        "no_answer": "（未作答）",
        "proposes": "（提议队伍：{team}）",
        "says": "——说：“{say}”",
        "votes": "投票：",
        "quest": "任务{quest}：{result}（{fails}张失败牌）",
        "duel": "题目“{prompt}”：{a} 回答“{aa}”；{b} 回答“{ba}”",
        "showdown": "{a} 选择了 {ac}，{b} 选择了 {bc}",
    },
}


def public_transcript(events: list[dict], lang: str = "en") -> str:
    S = SPOT[lang]
    L = lambda s: player_label(int(s), lang)
    lines = []
    for ev in events:
        if ev.get("visible_to") is not None:
            continue
        t = ev["t"]
        if t == "phase":
            lines.append(f"--- {ev['text']} ---")
        elif t == "speech":
            extra = S["proposes"].format(team=", ".join(L(s) for s in ev["team"])) if ev.get("team") else ""
            lines.append(f"{L(ev['seat'])}{extra}: \"{ev['text']}\"")
        elif t == "action":
            lines.append(
                f"{L(ev['seat'])} {ev['kind']}: {ev['text']}"
                + (S["says"].format(say=ev["say"]) if ev.get("say") else "")
            )
        elif t == "announce":
            lines.append(ev["text"])
        elif t in ("votes", "team_vote"):
            lines.append(S["votes"] + ", ".join(f"{L(v)}->{x}" for v, x in ev["votes"].items()))
        elif t == "quest":
            lines.append(
                S["quest"].format(quest=ev["quest"], result="SUCCESS" if ev["success"] else "FAIL", fails=ev["fails"])
            )
        elif t == "duel":
            lines.append(
                S["duel"].format(
                    prompt=ev["prompt"],
                    a=L(ev["a"]["seat"]),
                    aa=ev["a"]["answer"],
                    b=L(ev["b"]["seat"]),
                    ba=ev["b"]["answer"],
                )
            )
        elif t == "showdown":
            lines.append(
                S["showdown"].format(
                    a=L(ev["a"]["seat"]), ac=ev["a"]["choice"], b=L(ev["b"]["seat"]), bc=ev["b"]["choice"]
                )
            )
    return "\n".join(lines)


async def spot_the_human(llm, players, events, game_name: str, lang: str = "en") -> list[dict]:
    S = SPOT[lang]
    transcript = public_transcript(events, lang)
    human_seat = next(p.seat for p in players if p.model.id == "human")

    async def ask(p):
        labels = [player_label(x.seat, lang) for x in players if x is not p]
        msgs = [
            {"role": "system", "content": S["system"].format(game_name=game_name, label=player_label(p.seat, lang))},
            {"role": "user", "content": S["user"].format(transcript=transcript, candidates=", ".join(labels))},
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
                g = seat_of(guess)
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
            "tell": S["no_answer"],
            "thought": "",
        }

    return list(await asyncio.gather(*(ask(p) for p in players if p.model.id != "human")))
