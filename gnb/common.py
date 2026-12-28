from __future__ import annotations

import json
import re
from dataclasses import dataclass, field
from typing import Any, Callable

from .llm import LLMError
from .models import Model


def player_label(seat: int, lang: str = "en") -> str:
    return f"{seat}号" if lang == "zh" else f"Player {seat}"


def tr(table: dict, lang: str, key: str, **kw) -> str:
    s = table.get(lang, {}).get(key)
    if s is None:
        s = table["en"][key]
    return s.format(**kw) if kw else s


FRAME = {
    "en": {
        "log": "GAME LOG SO FAR:",
        "empty": "(nothing yet)",
        "reply": "Reply with ONLY this JSON:",
        "thought": '"<private reasoning, max 60 words>"',
        "footer": 'Always reply with ONLY the JSON object requested. The "thought" field is private: no other player will ever see it.',
        "invalid": "Your reply was invalid: {err}. Reply again with ONLY the JSON object, nothing else.",
    },
    "zh": {
        "log": "目前的游戏记录：",
        "empty": "（暂无）",
        "reply": "只回复下面这个 JSON：",
        "thought": '"<私密思考，不超过100字>"',
        "footer": (
            '请始终只回复要求的 JSON 对象。JSON 的键名和枚举取值（如 "approve"、"split"）保持英文原样，'
            '所有发言和思考内容请用中文。"thought" 字段是私密的，其他玩家永远看不到。'
        ),
        "invalid": "你的回复无效：{err}。请重新回复，只输出 JSON 对象，不要有其他内容。",
    },
}


@dataclass
class Player:
    seat: int
    model: Model
    role: str = ""
    team: str = ""
    word: str = ""
    alive: bool = True
    lang: str = "en"

    @property
    def label(self) -> str:
        return player_label(self.seat, self.lang)

    def to_public(self) -> dict:
        d = {"seat": self.seat, "label": self.label, **self.model.to_public(), "role": self.role, "team": self.team}
        if self.word:
            d["word"] = self.word
        return d


def assign_roles(players: list[Player], roles: list[str] | None, rng) -> None:
    if not roles or all(p.role for p in players):
        return
    rs = roles[:]
    rng.shuffle(rs)
    for p, r in zip(players, rs):
        p.role = r


def extract_json(text: str, required: tuple[str, ...] = ()) -> dict | None:
    if not text:
        return None
    t = re.sub(r"<think>.*?</think>", "", text, flags=re.S).strip()
    candidates: list[str] = [m.group(1) for m in re.finditer(r"```(?:json)?\s*(\{.*?\})\s*```", t, flags=re.S)]
    depth, start, in_str, esc = 0, None, False, False
    for i, ch in enumerate(t):
        if in_str:
            if esc:
                esc = False
            elif ch == "\\":
                esc = True
            elif ch == '"':
                in_str = False
            continue
        if ch == '"' and depth > 0:
            in_str = True
        elif ch == "{":
            if depth == 0:
                start = i
            depth += 1
        elif ch == "}" and depth > 0:
            depth -= 1
            if depth == 0 and start is not None:
                candidates.append(t[start : i + 1])
    for c in reversed(candidates):
        for variant in (c, re.sub(r",\s*([}\]])", r"\1", c)):
            try:
                obj = json.loads(variant)
            except Exception:
                continue
            if isinstance(obj, dict) and all(k in obj for k in required):
                return obj
    return None


def normalize_player(value: Any, valid_labels: list[str]) -> str | None:
    if value is None:
        return None
    m = re.search(r"\d+", str(value))
    if not m:
        return None
    n = int(m.group())
    return next((lbl for lbl in valid_labels if seat_of(lbl) == n), None)


def seat_of(label: Any) -> int:
    return int(re.search(r"\d+", str(label)).group())


CJK = re.compile(r"[\u3400-\u9fff]")


def clip(text: Any, max_words: int) -> str:
    s = str(text or "").replace("\n", " ").strip()
    if CJK.search(s):
        limit = max_words * 2
        return s if len(s) <= limit else s[:limit] + "…"
    words = s.split()
    return " ".join(words[:max_words]) + (" …" if len(words) > max_words else "")


def to_int(v: Any) -> int | None:
    try:
        return int(float(str(v).strip()))
    except Exception:
        return None


def log_text(lines: list[str], lang: str = "en") -> str:
    return "\n".join(lines) if lines else FRAME[lang]["empty"]


def build_prompt(
    log: list[str],
    action: str,
    task: str,
    reply: dict[str, str],
    state: str = "",
    markers: dict[str, str] | None = None,
    lang: str = "en",
) -> str:
    fr = FRAME[lang]
    spec = {"thought": fr["thought"], **reply}
    parts = [f"{fr['log']}\n{log_text(log, lang)}"]
    if state:
        parts.append(state)
    mk = "".join(f"{k}: {v}\n" for k, v in (markers or {}).items())
    parts.append(f"ACTION: {action}\n{mk}{task}")
    parts.append(fr["reply"] + "\n{" + ", ".join(f'"{k}": {v}' for k, v in spec.items()) + "}")
    return "\n\n".join(parts)


def f_text(key: str, label: str, max_words: int = 40, optional: bool = False) -> dict:
    return {"key": key, "type": "text", "label": label, "max_words": max_words, "optional": optional}


def f_choice(key: str, label: str, options: list[str], style: str = "buttons") -> dict:
    return {"key": key, "type": "choice", "label": label, "options": options, "style": style}


def f_multi(
    key: str, label: str, options: list[str], count: int | None = None, min_count: int = 1, max_count: int | None = None
) -> dict:
    return {
        "key": key,
        "type": "multi",
        "label": label,
        "options": options,
        "count": count,
        "min": count or min_count,
        "max": count or max_count or len(options),
    }


def f_number(key: str, label: str, lo: int, hi: int, optional: bool = False) -> dict:
    return {"key": key, "type": "number", "label": label, "min": lo, "max": hi, "optional": optional}


def form(*fields: dict, context: str = "", submit: str = "Send") -> dict:
    return {"fields": list(fields), "context": context, "submit": submit}


@dataclass
class GameContext:
    llm: Any
    game_id: str
    temperature: float = 0.7
    events: list[dict] = field(default_factory=list)
    calls: list[dict] = field(default_factory=list)
    fallbacks: int = 0
    errors: int = 0
    lang: str = "en"

    def label(self, seat: int) -> str:
        return player_label(seat, self.lang)

    def prompt(
        self,
        log: list[str],
        action: str,
        task: str,
        reply: dict[str, str],
        state: str = "",
        markers: dict[str, str] | None = None,
    ) -> str:
        return build_prompt(log, action, task, reply, state=state, markers=markers, lang=self.lang)

    def system(self, rules: str) -> str:
        return rules.rstrip() + "\n\n" + FRAME[self.lang]["footer"]

    def log_text(self, lines: list[str]) -> str:
        return log_text(lines, self.lang)

    def emit(self, event: dict):
        self.events.append(event)

    def phase(self, text: str):
        self.emit({"t": "phase", "text": text})

    def say(self, seat: int, kind: str, text: str, thought: str = "", visible_to: list[int] | None = None, **extra):
        ev = {"t": "speech", "kind": kind, "seat": seat, "text": text, "thought": thought, **extra}
        if visible_to is not None:
            ev["visible_to"] = visible_to
        self.emit(ev)

    def act(
        self,
        seat: int,
        kind: str,
        text: str,
        say: str = "",
        thought: str = "",
        visible_to: list[int] | None = None,
        **extra,
    ):
        ev = {"t": "action", "kind": kind, "seat": seat, "text": text, "say": say, "thought": thought, **extra}
        if visible_to is not None:
            ev["visible_to"] = visible_to
        self.emit(ev)

    def announce(self, text: str, style: str = "info", visible_to: list[int] | None = None, **extra):
        ev = {"t": "announce", "text": text, "style": style, **extra}
        if visible_to is not None:
            ev["visible_to"] = visible_to
        self.emit(ev)

    def board(self, title: str, text: str = "", private: dict[int, str] | None = None, **extra):
        self.emit({"t": "board", "title": title, "text": text, "private": private or {}, **extra})

    def votes(
        self, title: str, votes: dict[int, Any], thoughts: dict[int, str] | None = None, result: str = "", **extra
    ):
        self.emit({"t": "votes", "title": title, "votes": votes, "thoughts": thoughts or {}, "result": result, **extra})

    def scores(self, title: str, scores: dict[int, float]):
        self.emit({"t": "scores", "title": title, "scores": scores})

    async def ask(
        self,
        player: Player,
        system: str,
        user: str,
        required: tuple[str, ...],
        validate: Callable[[dict], str | None],
        fallback: Callable[[], dict],
        phase: str,
        form: dict | None = None,
    ) -> tuple[dict, bool]:
        messages = [{"role": "system", "content": system}, {"role": "user", "content": user}]
        record = {"seat": player.seat, "model": player.model.name, "phase": phase, "attempts": 0}
        for attempt in range(2):
            record["attempts"] = attempt + 1
            try:
                text, reasoning, meta = await self.llm.chat(
                    player.model, messages, temperature=self.temperature, form=form
                )
            except LLMError as e:
                self.errors += 1
                record["error"] = str(e)[:300]
                break
            record.update({k: v for k, v in meta.items() if k != "attempt"})
            obj = extract_json(text, required) or extract_json(reasoning, required)
            err = "reply was not a single valid JSON object with keys " + ", ".join(required)
            if obj is not None:
                err = validate(obj)
                if err is None:
                    record["ok"] = True
                    self.calls.append(record)
                    return obj, False
            record["last_invalid"] = (text or reasoning)[:400]
            messages = messages + [
                {"role": "assistant", "content": (text or "(empty)")[:2000]},
                {
                    "role": "user",
                    "content": FRAME[self.lang]["invalid"].format(err=err),
                },
            ]
        self.fallbacks += 1
        record["fallback"] = True
        self.calls.append(record)
        return fallback(), True


def team_results(players: list[Player], winner_team: str) -> dict[int, dict]:
    return {p.seat: {"won": p.team == winner_team, "score": 1.0 if p.team == winner_team else 0.0} for p in players}


def score_results(players: list[Player], scores: dict[int, float]) -> dict[int, dict]:
    best = max(scores.values())
    ranked = sorted(scores.values(), reverse=True)
    return {
        p.seat: {"won": scores[p.seat] == best, "score": scores[p.seat], "rank": ranked.index(scores[p.seat]) + 1}
        for p in players
    }
