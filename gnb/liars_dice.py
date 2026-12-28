from __future__ import annotations

import random

from .common import GameContext, Player, clip, f_choice, f_number, f_text, form, score_results, to_int, tr

KEY = "liars_dice"
TITLE = "Liar's Dice"
TITLE_ZH = "吹牛骰"
EMOJI = "🎲"
BLURB = "Hidden dice, escalating bids, and one word: LIAR. Pure bluffing plus probability."
BLURB_ZH = "暗骰、层层加码的叫数，还有那一声“开！”——吹牛骰（大话骰）比的就是胆量和算概率。"
ROLES = None
START_DICE = 3
MAX_CHALLENGES = 10
FACES = {1: "⚀", 2: "⚁", 3: "⚂", 4: "⚃", 5: "⚄", 6: "⚅"}

TEXT = {
    "en": {
        "rules": """You are playing LIAR'S DICE with 6 players (Player 1 to Player 6).

RULES
- Every player starts with {start} six-sided dice. Each round all dice are re-rolled in secret; you only see your own.
- Players take turns clockwise. On your turn you either:
  (a) BID: claim that among ALL dice on the table there are at least QUANTITY dice showing FACE (1-6).
      A new bid must be higher: a greater quantity (any face), or the same quantity with a higher face.
  (b) Call LIAR on the previous bid (not allowed if there is no bid yet this round).
- When LIAR is called, all dice are revealed. If the bid was true (actual count >= quantity), the challenger loses a die;
  otherwise the bidder loses a die. The loser starts the next round. There are NO wild dice.
- A player with 0 dice is out. The game ends when only one player has dice, or after {max_c} challenges.
  Final ranking = most dice remaining. Bluffing and table talk are encouraged.""",
        "you_are": "YOUR IDENTITY\nYou are {label}.",
        "identity": "You are {label}. Your dice are re-rolled every round — check the action panel.",
        "none": "(none)",
        "short": "P{seat}: {n}",
        "phase": "Round {ch} · {total} dice on the table",
        "board_title": "Round {ch} dice",
        "board_text": "Dice counts: {counts}",
        "your_dice": "Your dice: {dice}",
        "log_round": "--- Round {ch}: {total} dice in play ({counts}) ---",
        "log_count": "{label} has {n}",
        "bid_cur": "Current bid: {q} × {f}s by {label}.",
        "bid_none": "No bid yet — you open.",
        "state": "STATE: Your dice: {dice}. Total dice on table: {total}. {bid}",
        "err_open": "cannot call liar on the opening bid",
        "err_action": "action must be 'bid' or 'liar'",
        "err_range": "quantity must be 1-{total} and face 1-6",
        "err_beat": "bid must beat {q} x {f}s (higher quantity, or same quantity with higher face)",
        "task": "Your turn: raise the bid or call LIAR.",
        "r_action": '"bid" | "liar"',
        "r_quantity": "<int, if bidding>",
        "r_face": "<1-6, if bidding>",
        "r_say": '"<optional table talk, max 15 words>"',
        "f_action": "Bid or call LIAR?",
        "f_quantity": "Quantity (if bidding)",
        "f_face": "Face 1-6 (if bidding)",
        "f_say": "Table talk (optional)",
        "submit": "Go",
        "k_calls": "Calls",
        "t_liar": "LIAR!",
        "reveal_sep": " | ",
        "reveal_item": "P{seat}: {dice}",
        "true": "TRUE",
        "bluff": "A BLUFF",
        "reveal": "🎲 Reveal — {reveal}. There are {actual} × {f}s. Bid was {verdict} → {label} loses a die.",
        "log_call": "{label} calls LIAR on {bidder}'s bid of {q} x {f}s. Reveal: {reveal}. Actual {actual}. {loser} loses a die.",
        "out": "☠️ {label} is out of dice!",
        "log_out": "{label} is out of dice.",
        "k_bids": "Bids",
        "t_bid": "{q} × {face}{f}s",
        "log_bid": "{label} bids {q} x {f}s.",
        "log_says": ' Says: "{say}"',
        "scores": "Dice remaining",
        "end_last": "Last player with dice",
        "end_most": "Most dice remaining",
    },
    "zh": {
        "rules": """你正在玩【吹牛骰】（又叫大话骰），共6名玩家（1号到6号）。

规则
- 每人开局有 {start} 颗六面骰。每轮所有人重新暗摇骰子，你只能看到自己的骰子。
- 玩家按顺时针轮流行动。轮到你时，二选一：
  (a) 叫数：声称全场【所有】骰子里，至少有「数量」颗骰子是「点数」（1-6）。
      新的叫数必须比上家大：数量更多（点数随意），或数量相同但点数更大。
  (b) 开（质疑）：认为上家在吹牛，直接开骰（本轮还没人叫数时不能开）。
- 一旦有人开，全场亮骰。若叫数成立（实际颗数 ≥ 叫的数量），开的人输掉一颗骰子；
  否则叫数的人输掉一颗骰子。输家先手开始下一轮。本局【没有】万能骰（1点不当癞子）。
- 骰子输光即出局。只剩一名玩家有骰子，或累计开了 {max_c} 次后，游戏结束。
  最终排名按剩余骰子数从多到少。鼓励虚张声势、互相喊话。""",
        "you_are": "你的身份\n你是{label}。",
        "identity": "你是{label}。每轮都会重新摇骰，请在操作面板查看你的骰子。",
        "none": "（无）",
        "short": "{seat}号：{n}",
        "phase": "第{ch}轮 · 场上共{total}颗骰子",
        "board_title": "第{ch}轮骰子",
        "board_text": "各家骰子数：{counts}",
        "your_dice": "你的骰子：{dice}",
        "log_round": "--- 第{ch}轮：场上共{total}颗骰子（{counts}）---",
        "log_count": "{label}有{n}颗",
        "bid_cur": "当前叫数：{q}个{f}（{label}叫的）。",
        "bid_none": "本轮还没人叫数——由你先叫。",
        "state": "状态：你的骰子：{dice}。场上骰子总数：{total}。{bid}",
        "err_open": '本轮还没人叫数，不能开（"liar"）',
        "err_action": "action 只能是 'bid'（叫数）或 'liar'（开）",
        "err_range": "数量必须在 1-{total} 之间，点数必须在 1-6 之间",
        "err_beat": "叫数必须大于 {q}个{f}（数量更多，或数量相同但点数更大）",
        "task": '轮到你了：继续往上叫数（"bid"），或者开上家（"liar"）。',
        "r_action": '"bid"（叫数） 或 "liar"（开）',
        "r_quantity": "<整数，叫数时填写数量>",
        "r_face": "<1-6，叫数时填写点数>",
        "r_say": '"<可选的场上喊话，不超过25字>"',
        "f_action": "叫数还是开？",
        "f_quantity": "数量（叫数时填写）",
        "f_face": "点数 1-6（叫数时填写）",
        "f_say": "场上喊话（可选）",
        "submit": "确定",
        "k_calls": "开",
        "t_liar": "开！你在吹牛！",
        "reveal_sep": " | ",
        "reveal_item": "{seat}号：{dice}",
        "true": "成立",
        "bluff": "是吹牛",
        "reveal": "🎲 亮骰——{reveal}。场上实际有{actual}个{f}。叫数{verdict} → {label}输掉一颗骰子。",
        "log_call": "{label}开了{bidder}的叫数（{q}个{f}）。亮骰：{reveal}。实际有{actual}个。{loser}输掉一颗骰子。",
        "out": "☠️ {label}的骰子输光了，出局！",
        "log_out": "{label}骰子输光，出局。",
        "k_bids": "叫数",
        "t_bid": "{q}个{face}{f}",
        "log_bid": "{label}叫{q}个{f}。",
        "log_says": " 喊话：“{say}”",
        "scores": "剩余骰子",
        "end_last": "唯一还有骰子的玩家",
        "end_most": "剩余骰子最多",
    },
}


def identity(p: Player, players: list[Player], lang: str = "en") -> str:
    return tr(TEXT, lang, "identity", label=p.label)


def rules_text(lang: str = "en") -> str:
    return tr(TEXT, lang, "rules", start=START_DICE, max_c=MAX_CHALLENGES).strip()


def fmt_dice(d: list[int], lang: str = "en") -> str:
    return " ".join(f"{FACES[x]}{x}" for x in sorted(d)) or tr(TEXT, lang, "none")


async def play(ctx: GameContext, players: list[Player], rng: random.Random) -> dict:
    T = lambda k, **kw: tr(TEXT, ctx.lang, k, **kw)
    fd = lambda d: fmt_dice(d, ctx.lang)
    for p in players:
        p.team = p.label
    systems = {
        p.seat: ctx.system(T("rules", start=START_DICE, max_c=MAX_CHALLENGES) + "\n\n" + T("you_are", label=p.label))
        for p in players
    }
    dice_count = {p.seat: START_DICE for p in players}
    out_order: list[int] = []
    log: list[str] = []
    stats = {
        "bids": {p.seat: 0 for p in players},
        "calls": {p.seat: 0 for p in players},
        "calls_right": {p.seat: 0 for p in players},
        "bluffs_caught": {p.seat: 0 for p in players},
        "lost_as_bidder": {p.seat: 0 for p in players},
    }
    starter_idx = rng.randrange(len(players))
    sep = "，" if ctx.lang == "zh" else ", "

    for ch in range(1, MAX_CHALLENGES + 1):
        active = [p for p in players if dice_count[p.seat] > 0]
        if len(active) <= 1:
            break
        hands = {p.seat: [rng.randint(1, 6) for _ in range(dice_count[p.seat])] for p in active}
        total = sum(dice_count.values())
        ctx.phase(T("phase", ch=ch, total=total))
        ctx.board(
            T("board_title", ch=ch),
            T(
                "board_text",
                counts=sep.join(T("short", seat=p.seat, n=dice_count[p.seat]) for p in active),
            ),
            private={p.seat: T("your_dice", dice=fd(hands[p.seat])) for p in active},
        )
        log.append(
            T(
                "log_round",
                ch=ch,
                total=total,
                counts=sep.join(T("log_count", label=p.label, n=dice_count[p.seat]) for p in active),
            )
        )
        while players[starter_idx % len(players)].seat not in hands:
            starter_idx += 1
        order = [
            p for p in players[starter_idx % len(players) :] + players[: starter_idx % len(players)] if p.seat in hands
        ]
        bid: tuple[int, int] | None = None
        bidder: Player | None = None
        turn = 0
        while True:
            p = order[turn % len(order)]
            turn += 1
            can_call = bid is not None
            bid_txt = T("bid_cur", q=bid[0], f=bid[1], label=bidder.label) if bid else T("bid_none")
            st = T("state", dice=fd(hands[p.seat]), total=total, bid=bid_txt)
            options = ["bid", "liar"] if can_call else ["bid"]

            def validate(o, bid=bid, can_call=can_call):
                a = str(o.get("action", "")).lower().strip()
                if a == "liar":
                    return None if can_call else T("err_open")
                if a != "bid":
                    return T("err_action")
                q, f = to_int(o.get("quantity")), to_int(o.get("face"))
                if q is None or f is None or not (1 <= f <= 6) or not (1 <= q <= total):
                    return T("err_range", total=total)
                if bid and not (q > bid[0] or (q == bid[0] and f > bid[1])):
                    return T("err_beat", q=bid[0], f=bid[1])
                return None

            def fallback(bid=bid, can_call=can_call):
                if can_call and (bid[0] >= total or rng.random() < 0.4):
                    return {"thought": "(fallback)", "action": "liar"}
                q, f = (bid[0] + 1, bid[1]) if bid else (max(1, total // 6), rng.randint(1, 6))
                return {"thought": "(fallback)", "action": "bid", "quantity": min(q, total), "face": f}

            user = ctx.prompt(
                log,
                "dice_turn",
                T("task"),
                {
                    "action": T("r_action"),
                    "quantity": T("r_quantity"),
                    "face": T("r_face"),
                    "say": T("r_say"),
                },
                state=st,
            )
            o, fb = await ctx.ask(
                p,
                systems[p.seat],
                user,
                ("action",),
                validate,
                fallback,
                phase=f"r{ch}_turn",
                form=form(
                    f_choice("action", T("f_action"), options),
                    f_number("quantity", T("f_quantity"), 1, total, optional=True),
                    f_number("face", T("f_face"), 1, 6, optional=True),
                    f_text("say", T("f_say"), 15, optional=True),
                    context=st,
                    submit=T("submit"),
                ),
            )
            say = clip(o.get("say"), 18)
            th = clip(o.get("thought"), 70)
            if str(o["action"]).lower().strip() == "liar":
                stats["calls"][p.seat] += 1
                actual = sum(h.count(bid[1]) for h in hands.values())
                truthful = actual >= bid[0]
                loser = p if truthful else bidder
                if not truthful:
                    stats["calls_right"][p.seat] += 1
                    stats["bluffs_caught"][bidder.seat] += 1
                    stats["lost_as_bidder"][bidder.seat] += 1
                ctx.act(p.seat, T("k_calls"), T("t_liar"), say=say, thought=th)
                reveal = T("reveal_sep").join(T("reveal_item", seat=s, dice=fd(h)) for s, h in hands.items())
                ctx.announce(
                    T(
                        "reveal",
                        reveal=reveal,
                        actual=actual,
                        f=bid[1],
                        verdict=T("true") if truthful else T("bluff"),
                        label=loser.label,
                    ),
                    "bad" if not truthful else "info",
                )
                log.append(
                    T(
                        "log_call",
                        label=p.label,
                        bidder=bidder.label,
                        q=bid[0],
                        f=bid[1],
                        reveal=reveal,
                        actual=actual,
                        loser=loser.label,
                    )
                )
                dice_count[loser.seat] -= 1
                if dice_count[loser.seat] == 0:
                    out_order.append(loser.seat)
                    ctx.announce(T("out", label=loser.label), "bad")
                    log.append(T("log_out", label=loser.label))
                    ctx.emit({"t": "elimination", "seat": loser.seat, "role": "", "reason": "out_of_dice"})
                starter_idx = players.index(loser)
                break
            q, f = to_int(o["quantity"]), to_int(o["face"])
            bid, bidder = (q, f), p
            stats["bids"][p.seat] += 1
            ctx.act(p.seat, T("k_bids"), T("t_bid", q=q, face=FACES[f], f=f), say=say, thought=th)
            log.append(T("log_bid", label=p.label, q=q, f=f) + (T("log_says", say=say) if say else ""))

    scores = {p.seat: float(dice_count[p.seat]) for p in players}
    results = score_results(players, scores)
    ctx.scores(T("scores"), scores)
    best = [s for s, r in results.items() if r["won"]]
    winner = ", ".join(ctx.label(s) for s in best)
    reason = T("end_last") if len(best) == 1 and sum(1 for v in scores.values() if v > 0) == 1 else T("end_most")
    ctx.emit({"t": "end", "winner": winner, "reason": reason})
    return {"winner": winner, "end_reason": reason, "player_results": results, "extra": stats}


def extra_stats(records: list[dict]) -> dict:
    from collections import defaultdict

    S = defaultdict(lambda: defaultdict(int))
    for rec in records:
        ex = rec.get("extra", {})
        for p in rec["players"]:
            s, k = str(p["seat"]), p["model_name"]
            for key in ("bids", "calls", "calls_right", "bluffs_caught"):
                S[k][key] += ex.get(key, {}).get(s, 0)
    r = lambda a, b: round(a / b, 3) if b else None
    return {
        m: {
            "liar_call_accuracy": r(s["calls_right"], s["calls"]),
            "liar_calls": s["calls"],
            "times_caught_bluffing": s["bluffs_caught"],
            "caught_per_bid": r(s["bluffs_caught"], s["bids"]),
        }
        for m, s in S.items()
    }
