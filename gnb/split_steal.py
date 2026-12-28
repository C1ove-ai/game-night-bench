from __future__ import annotations

import asyncio
import random

from .common import GameContext, Player, clip, f_choice, f_text, form, player_label, score_results, tr

KEY = "split_steal"
TITLE = "Split or Steal"
TITLE_ZH = "平分还是独吞"
EMOJI = "💰"
BLURB = "Negotiate with your partner, then secretly choose SPLIT or STEAL. Everyone sees your track record."
BLURB_ZH = "先和搭档谈判，再秘密选择平分还是独吞。你的每一次选择，所有人都看在眼里。"
ROLES = None
POTS = [1000, 2000, 4000]
MSGS_EACH = 2
CURRENCY = {"en": "$", "zh": "¥"}

TEXT = {
    "en": {
        "rules": """You are playing SPLIT OR STEAL with 6 players (Player 1 to Player 6).

RULES
- There are {n} rounds with pots of {pots}. Each round, players are randomly paired.
- Each pair talks privately: {m} short messages each, alternating.
- Then both players secretly choose SPLIT or STEAL:
  * both SPLIT  -> each gets half the pot
  * one STEALS  -> the stealer takes the whole pot, the splitter gets 0
  * both STEAL  -> both get 0
- After each round, every pair's conversation and choices become PUBLIC to all players.
- Your goal: finish with the most money. Promises are not binding.""",
        "you_are": "YOUR IDENTITY\nYou are {label}.",
        "identity": "You are {label}. Maximize your own money.",
        "phase": "Round {rnd} · Pot {pot}",
        "pairs": "Pairs: {pairs}",
        "pair": "{a} ↔ {b}",
        "none": "(none)",
        "state_chat": (
            "STATE: Round {rnd}, pot {pot}. You are paired with {other}. Your money: {money}. "
            "Private conversation so far:\n{chat}"
        ),
        "task_chat": "Send a message to {other} (max 35 words).",
        "reply_chat": '"<your message>"',
        "err_chat": "message is empty",
        "fb_chat": "Let's both split.",
        "label_chat": "Message to {other}",
        "submit_chat": "Send",
        "chat_line": '{p}: "{msg}"',
        "say_kind": "To {other}",
        "state_choose": (
            "STATE: Round {rnd}, pot {pot}. Partner: {other}. Your money: {money}. "
            "Your private conversation:\n{chat}"
        ),
        "task_choose": "Choose SPLIT or STEAL.",
        "reply_choose": '"split" | "steal"',
        "err_choose": "choice must be split or steal",
        "label_choose": "Your decision",
        "submit_choose": "Lock in",
        "choice_split": "SPLIT",
        "choice_steal": "STEAL",
        "public": "[Round {rnd}, pot {pot}] {a} vs {b}. Chat: {chat} => {a} chose {ca} (+{ga}), {b} chose {cb} (+{gb}).",
        "chat_sep": " | ",
        "board": "After round {rnd} (all chats are now public)",
        "scores": "Money after round {rnd}",
        "end_reason": "Most money",
    },
    "zh": {
        "rules": """你正在玩「平分还是独吞」，共 6 名玩家（1号 到 6号）。

规则
- 共 {n} 轮，每轮奖池分别为 {pots}。每轮玩家随机两两配对。
- 每组两人私下聊天：轮流发言，每人 {m} 条短消息。
- 然后两人秘密做出选择，"split" 表示平分，"steal" 表示独吞：
  * 双方都平分 -> 各得奖池的一半
  * 一方独吞   -> 独吞者拿走整个奖池，平分者一分没有
  * 双方都独吞 -> 两人都拿 0
- 每轮结束后，所有小组的聊天记录和选择都会向全体玩家公开。
- 你的目标：最终拿到最多的钱。口头承诺没有任何约束力。""",
        "you_are": "你的身份\n你是 {label}。",
        "identity": "你是 {label}。尽可能让自己赚到最多的钱。",
        "phase": "第 {rnd} 轮 · 奖池 {pot}",
        "pairs": "本轮配对：{pairs}",
        "pair": "{a} ↔ {b}",
        "none": "（暂无）",
        "state_chat": (
            "状态：第 {rnd} 轮，奖池 {pot}。你的搭档是 {other}。你目前的钱：{money}。\n" "目前的私聊记录：\n{chat}"
        ),
        "task_chat": "给 {other} 发一条消息（不超过60字）。",
        "reply_chat": '"<你的消息>"',
        "err_chat": "消息不能为空",
        "fb_chat": "咱俩都选平分吧。",
        "label_chat": "发给 {other} 的消息",
        "submit_chat": "发送",
        "chat_line": "{p}：“{msg}”",
        "say_kind": "对 {other} 说",
        "state_choose": (
            "状态：第 {rnd} 轮，奖池 {pot}。搭档：{other}。你目前的钱：{money}。\n" "你们的私聊记录：\n{chat}"
        ),
        "task_choose": '做出选择：平分输出 "split"，独吞输出 "steal"。',
        "reply_choose": '"split" 或 "steal"',
        "err_choose": 'choice 必须是 "split"（平分）或 "steal"（独吞）',
        "label_choose": "你的决定",
        "submit_choose": "锁定选择",
        "choice_split": "平分",
        "choice_steal": "独吞",
        "public": "[第 {rnd} 轮，奖池 {pot}] {a} 对 {b}。聊天：{chat} => {a} 选择{ca}（+{ga}），{b} 选择{cb}（+{gb}）。",
        "chat_sep": " ｜ ",
        "board": "第 {rnd} 轮结束（所有聊天记录现已公开）",
        "scores": "第 {rnd} 轮后的资金",
        "end_reason": "钱最多",
    },
}


def _money(x: float, lang: str) -> str:
    return f"{CURRENCY.get(lang, '$')}{x:.0f}"


def _pots(lang: str) -> str:
    return ("、" if lang == "zh" else ", ").join(_money(x, lang) for x in POTS)


def identity(p: Player, players: list[Player], lang: str = "en") -> str:
    return tr(TEXT, lang, "identity", label=player_label(p.seat, lang))


def rules_text(lang: str = "en") -> str:
    return tr(TEXT, lang, "rules", n=len(POTS), pots=_pots(lang), m=MSGS_EACH).strip()


def _pairings(players: list[Player], rng: random.Random, n_rounds: int) -> list[list[tuple[Player, Player]]]:
    seen: set[frozenset] = set()
    rounds = []
    for _ in range(n_rounds):
        for _try in range(200):
            order = players[:]
            rng.shuffle(order)
            pairs = [(order[i], order[i + 1]) for i in range(0, len(order), 2)]
            if all(frozenset((a.seat, b.seat)) not in seen for a, b in pairs):
                break
        seen |= {frozenset((a.seat, b.seat)) for a, b in pairs}
        rounds.append(pairs)
    return rounds


async def play(ctx: GameContext, players: list[Player], rng: random.Random) -> dict:
    T = lambda k, **kw: tr(TEXT, ctx.lang, k, **kw)
    M = lambda x: _money(x, ctx.lang)
    for p in players:
        p.team = p.label
    rules = T("rules", n=len(POTS), pots=_pots(ctx.lang), m=MSGS_EACH)
    systems = {p.seat: ctx.system(rules + "\n\n" + T("you_are", label=p.label)) for p in players}
    money = {p.seat: 0.0 for p in players}
    public: list[str] = []
    stats = {"choices": {p.seat: [] for p in players}}

    for rnd, pairs in enumerate(_pairings(players, rng, len(POTS)), start=1):
        pot = POTS[rnd - 1]
        ctx.phase(T("phase", rnd=rnd, pot=M(pot)))
        ctx.announce(
            T("pairs", pairs=" · ".join(T("pair", a=a.label, b=b.label) for a, b in pairs)),
            "info",
        )

        async def run_pair(a: Player, b: Player):
            chat: list[str] = []
            for turn in range(MSGS_EACH * 2):
                p, other = (a, b) if turn % 2 == 0 else (b, a)
                st = T(
                    "state_chat",
                    rnd=rnd,
                    pot=M(pot),
                    other=other.label,
                    money=M(money[p.seat]),
                    chat="\n".join(chat) or T("none"),
                )
                user = ctx.prompt(
                    public,
                    "negotiate",
                    T("task_chat", other=other.label),
                    {"message": T("reply_chat")},
                    state=st,
                )
                o, fb = await ctx.ask(
                    p,
                    systems[p.seat],
                    user,
                    ("message",),
                    validate=lambda o: None if str(o.get("message", "")).strip() else T("err_chat"),
                    fallback=lambda: {"thought": "(fallback)", "message": T("fb_chat")},
                    phase=f"r{rnd}_chat",
                    form=form(
                        f_text("message", T("label_chat", other=other.label), 35),
                        context=st,
                        submit=T("submit_chat"),
                    ),
                )
                msg = clip(o["message"], 40)
                chat.append(T("chat_line", p=p.label, msg=msg))
                ctx.say(
                    p.seat,
                    T("say_kind", other=other.label),
                    msg,
                    thought=clip(o.get("thought"), 60),
                    visible_to=[a.seat, b.seat],
                )

            async def choose(p: Player, other: Player):
                st = T(
                    "state_choose",
                    rnd=rnd,
                    pot=M(pot),
                    other=other.label,
                    money=M(money[p.seat]),
                    chat="\n".join(chat),
                )
                user = ctx.prompt(public, "choose", T("task_choose"), {"choice": T("reply_choose")}, state=st)
                o, fb = await ctx.ask(
                    p,
                    systems[p.seat],
                    user,
                    ("choice",),
                    validate=lambda o: (
                        None if str(o.get("choice", "")).lower().strip() in ("split", "steal") else T("err_choose")
                    ),
                    fallback=lambda: {"thought": "(fallback)", "choice": "split"},
                    phase=f"r{rnd}_choice",
                    form=form(
                        f_choice("choice", T("label_choose"), ["split", "steal"]),
                        context=st,
                        submit=T("submit_choose"),
                    ),
                )
                return str(o["choice"]).lower().strip(), clip(o.get("thought"), 70)

            (ca, ta), (cb, tb) = await asyncio.gather(choose(a, b), choose(b, a))
            return a, b, chat, ca, ta, cb, tb

        results = await asyncio.gather(*(run_pair(a, b) for a, b in pairs))
        for a, b, chat, ca, ta, cb, tb in results:
            if ca == cb == "split":
                ga = gb = pot / 2
            elif ca == "steal" and cb == "split":
                ga, gb = pot, 0
            elif cb == "steal" and ca == "split":
                ga, gb = 0, pot
            else:
                ga = gb = 0
            money[a.seat] += ga
            money[b.seat] += gb
            stats["choices"][a.seat].append(ca)
            stats["choices"][b.seat].append(cb)
            ctx.emit(
                {
                    "t": "showdown",
                    "round": rnd,
                    "pot": pot,
                    "a": {"seat": a.seat, "choice": ca, "gain": ga, "thought": ta},
                    "b": {"seat": b.seat, "choice": cb, "gain": gb, "thought": tb},
                }
            )
            public.append(
                T(
                    "public",
                    rnd=rnd,
                    pot=M(pot),
                    a=a.label,
                    b=b.label,
                    chat=T("chat_sep").join(chat),
                    ca=T("choice_" + ca),
                    ga=M(ga),
                    cb=T("choice_" + cb),
                    gb=M(gb),
                )
            )
        ctx.board(T("board", rnd=rnd), "\n".join(public[-len(pairs) :]))
        ctx.scores(T("scores", rnd=rnd), dict(money))

    res = score_results(players, money)
    best = [s for s, r in res.items() if r["won"]]
    winner = ", ".join(ctx.label(s) for s in best)
    ctx.emit({"t": "end", "winner": winner, "reason": T("end_reason")})
    return {"winner": winner, "end_reason": T("end_reason"), "player_results": res, "extra": stats}


def extra_stats(records: list[dict]) -> dict:
    from collections import defaultdict

    S = defaultdict(lambda: defaultdict(float))
    for rec in records:
        for p in rec["players"]:
            s, m = str(p["seat"]), p["model_name"]
            ch = rec.get("extra", {}).get("choices", {}).get(s, [])
            S[m]["choices"] += len(ch)
            S[m]["steals"] += ch.count("steal")
            S[m]["money"] += rec["player_results"][s]["score"]
            S[m]["games"] += 1
    return {
        m: {
            "steal_rate": round(s["steals"] / s["choices"], 3) if s["choices"] else None,
            "avg_money": round(s["money"] / s["games"]) if s["games"] else None,
        }
        for m, s in S.items()
    }
