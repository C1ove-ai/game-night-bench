from __future__ import annotations

import random
from collections import Counter
from itertools import combinations

from .common import GameContext, Player, clip, f_choice, f_number, f_text, form, score_results, to_int, tr

KEY = "poker"
TITLE = "Texas Hold'em"
TITLE_ZH = "德州扑克"
EMOJI = "🃏"
BLURB = "No-limit Hold'em with table talk. Read the bluffs, size your bets, take their chips."
BLURB_ZH = "无限注德州扑克，允许场上喊话。看穿诈唬、算好下注，把对手的筹码都赢过来。"
ROLES = None
START_CHIPS = 1000
SB, BB = 10, 20
N_HANDS = 8
MAX_RAISES = 4

RANKS = "23456789TJQKA"
SUITS = {"s": "♠", "h": "♥", "d": "♦", "c": "♣"}
CATS = [
    "High Card",
    "Pair",
    "Two Pair",
    "Three of a Kind",
    "Straight",
    "Flush",
    "Full House",
    "Four of a Kind",
    "Straight Flush",
]
CATS_ZH = ["高牌", "一对", "两对", "三条", "顺子", "同花", "葫芦", "四条", "同花顺"]
STREETS = ("Pre-flop", "Flop", "Turn", "River")
STREETS_ZH = {"Pre-flop": "翻牌前", "Flop": "翻牌", "Turn": "转牌", "River": "河牌"}

TEXT = {
    "en": {
        "rules": """You are playing NO-LIMIT TEXAS HOLD'EM poker with 6 players (Player 1 to Player 6).

RULES
- Everyone starts with {chips} chips. Blinds are {sb}/{bb}. The game lasts {hands} hands (or until one player has all chips).
- Each hand: 2 private hole cards, then betting rounds Pre-flop, Flop (3 cards), Turn (1), River (1).
- On your turn: fold, check (if nothing to call), call, or raise. "raise" means raising TO a total bet amount for this street.
  Going all-in is a raise to your full stack (or a call if you cannot cover the bet). Max {max_r} raises per street.
- Best 5-card hand from your 2 cards + 5 board cards wins the pot. Side pots are handled automatically.
- Final ranking = chip count after the last hand. Table talk and bluffing are allowed.""",
        "you_are": "YOUR IDENTITY\nYou are {label}.",
        "identity": "You are {label}. Your hole cards appear on the board panel each hand.",
        "short": "P{seat}: {n}",
        "sep": ", ",
        "phase": "Hand {n} · Button: {label}",
        "board_title": "Hand {n}",
        "board_text": "Stacks: {stacks}",
        "your_cards": "Your cards: {cards}",
        "log_hand": "=== Hand {n}. Button {label}. Stacks: {stacks} ===",
        "log_blinds": "{sb} posts SB {sba}, {bb} posts BB {bba}.",
        "street_ann": "{street}: {board} · Pot {pot}",
        "log_street": "--- {street}: {board} (pot {pot}) ---",
        "folded": " (folded)",
        "state": "STATE: Hand {n}, {street}. Your cards: {cards}. Board: {board}. Pot: {pot}. Your stack: {stack}. "
        "To call: {to_call}. {raise_txt}Stacks: {stacks}.",
        "raise_range": "Raise to between {lo} and {hi} (all-in = {hi}). ",
        "err_action": "action must be one of {opts}",
        "err_raise": "raise needs an integer amount between {lo} and {hi}",
        "task": "Your turn. Options: {opts}.",
        "r_amount": "<raise-to total, only if raising>",
        "r_say": '"<optional table talk, max 15 words>"',
        "f_action": "Your move",
        "f_amount": "Raise to ({lo}-{hi})",
        "f_say": "Table talk (optional)",
        "submit": "Act",
        "a_fold": "folds",
        "a_check": "checks",
        "a_call": "calls {amt}",
        "a_raise": "raises to {amt}",
        "allin": " (ALL-IN)",
        "log_act": "{label} {txt}.",
        "log_says": ' Says: "{say}"',
        "win_fold": "💰 {label} wins {pot} (everyone else folded).",
        "log_win_fold": "{label} wins {pot} uncontested.",
        "shown_item": "P{seat}: {cards} ({cat})",
        "showdown": "🃏 Showdown on {board} — {shown}",
        "log_showdown": "Showdown. Board {board}. {shown}",
        "win_with": "{label} wins with {cat}",
        "log_winners": "Winners: {labels}",
        "scores": "Final chip counts",
        "end": "Most chips after {hands} hands",
    },
    "zh": {
        "rules": """你正在玩【无限注德州扑克】，共6名玩家（1号到6号）。

规则
- 每人起始筹码 {chips}，盲注为小盲 {sb} / 大盲 {bb}。共打 {hands} 手牌（或有人赢光所有筹码时提前结束）。
- 每手牌：每人先发2张底牌（只有自己能看到），然后依次进行四轮下注：翻牌前、翻牌（发3张公共牌）、转牌（1张）、河牌（1张）。
- 轮到你时可以：弃牌、过牌（无需跟注时）、跟注或加注。“加注”指把本轮你的下注总额加注【到】某个数额。
  全下就是加注到你的全部筹码（如果筹码不够跟注，则视为全下跟注）。每轮下注最多加注 {max_r} 次。
- 用你的2张底牌加5张公共牌组成最大的5张牌型，最大者赢得底池。边池由系统自动结算。
- 最终排名按最后一手牌结束后的筹码数。允许场上喊话和诈唬。
- 牌型从大到小：同花顺 > 四条 > 葫芦 > 同花 > 顺子 > 三条 > 两对 > 一对 > 高牌。""",
        "you_are": "你的身份\n你是{label}。",
        "identity": "你是{label}。每手牌你的底牌会显示在牌桌面板上。",
        "short": "{seat}号：{n}",
        "sep": "，",
        "phase": "第{n}手牌 · 庄家：{label}",
        "board_title": "第{n}手牌",
        "board_text": "筹码：{stacks}",
        "your_cards": "你的底牌：{cards}",
        "log_hand": "=== 第{n}手牌。庄家：{label}。筹码：{stacks} ===",
        "log_blinds": "{sb}下小盲 {sba}，{bb}下大盲 {bba}。",
        "street_ann": "{street}：{board} · 底池 {pot}",
        "log_street": "--- {street}：{board}（底池 {pot}）---",
        "folded": "（已弃牌）",
        "state": "状态：第{n}手牌，{street}。你的底牌：{cards}。公共牌：{board}。底池：{pot}。你的筹码：{stack}。"
        "需跟注：{to_call}。{raise_txt}各家筹码：{stacks}。",
        "raise_range": "可加注到 {lo} 至 {hi}（全下 = {hi}）。",
        "err_action": "action 必须是以下之一：{opts}",
        "err_raise": '加注（"raise"）需要填写 {lo} 到 {hi} 之间的整数 amount',
        "task": '轮到你行动。可选操作：{opts}（"fold"=弃牌，"check"=过牌，"call"=跟注，"raise"=加注）。',
        "r_amount": "<加注后的本轮下注总额，仅加注时填写>",
        "r_say": '"<可选的场上喊话，不超过25字>"',
        "f_action": "你的操作",
        "f_amount": "加注到（{lo}-{hi}）",
        "f_say": "场上喊话（可选）",
        "submit": "行动",
        "a_fold": "弃牌",
        "a_check": "过牌",
        "a_call": "跟注 {amt}",
        "a_raise": "加注到 {amt}",
        "allin": "（全下）",
        "log_act": "{label}{txt}。",
        "log_says": " 喊话：“{say}”",
        "win_fold": "💰 其他人全部弃牌，{label}赢得底池 {pot}。",
        "log_win_fold": "{label}无人争夺，赢得底池 {pot}。",
        "shown_item": "{seat}号：{cards}（{cat}）",
        "showdown": "🃏 摊牌，公共牌 {board}——{shown}",
        "log_showdown": "摊牌。公共牌 {board}。{shown}",
        "win_with": "{label}以{cat}获胜",
        "log_winners": "赢家：{labels}",
        "scores": "最终筹码",
        "end": "{hands}手牌后筹码最多",
    },
}


def identity(p: Player, players: list[Player], lang: str = "en") -> str:
    return tr(TEXT, lang, "identity", label=p.label)


def rules_text(lang: str = "en") -> str:
    return tr(TEXT, lang, "rules", chips=START_CHIPS, sb=SB, bb=BB, hands=N_HANDS, max_r=MAX_RAISES).strip()


def card_str(c: str) -> str:
    return c[0].replace("T", "10") + SUITS[c[1]]


def cards_str(cs) -> str:
    return " ".join(card_str(c) for c in cs) if cs else "—"


def score5(cards) -> tuple:
    vals = sorted((RANKS.index(c[0]) + 2 for c in cards), reverse=True)
    suits = [c[1] for c in cards]
    cnt = Counter(vals)
    groups = sorted(cnt.items(), key=lambda kv: (kv[1], kv[0]), reverse=True)
    flush = len(set(suits)) == 1
    uniq = sorted(set(vals), reverse=True)
    straight_hi = None
    if len(uniq) == 5:
        if uniq[0] - uniq[4] == 4:
            straight_hi = uniq[0]
        elif uniq == [14, 5, 4, 3, 2]:
            straight_hi = 5
    if straight_hi and flush:
        return (8, straight_hi)
    if groups[0][1] == 4:
        return (7, groups[0][0], groups[1][0])
    if groups[0][1] == 3 and groups[1][1] == 2:
        return (6, groups[0][0], groups[1][0])
    if flush:
        return (5, *vals)
    if straight_hi:
        return (4, straight_hi)
    if groups[0][1] == 3:
        return (3, groups[0][0], *[v for v in vals if v != groups[0][0]])
    if groups[0][1] == 2 and groups[1][1] == 2:
        hi, lo = groups[0][0], groups[1][0]
        return (2, hi, lo, next(v for v in vals if v not in (hi, lo)))
    if groups[0][1] == 2:
        return (1, groups[0][0], *[v for v in vals if v != groups[0][0]])
    return (0, *vals)


def best_hand(cards7) -> tuple:
    return max(score5(c) for c in combinations(cards7, 5))


async def play(ctx: GameContext, players: list[Player], rng: random.Random) -> dict:
    T = lambda k, **kw: tr(TEXT, ctx.lang, k, **kw)
    zh = ctx.lang == "zh"
    cat = lambda i: CATS_ZH[i] if zh else CATS[i]
    sname = lambda s: STREETS_ZH[s] if zh else s
    sep = T("sep")
    for p in players:
        p.team = p.label
    rules = T("rules", chips=START_CHIPS, sb=SB, bb=BB, hands=N_HANDS, max_r=MAX_RAISES)
    systems = {p.seat: ctx.system(rules + "\n\n" + T("you_are", label=p.label)) for p in players}
    chips = {p.seat: START_CHIPS for p in players}
    log: list[str] = []
    stats = {
        k: {p.seat: 0 for p in players}
        for k in ("hands", "vpip", "raises", "calls", "folds", "showdowns", "showdown_wins", "pots_won")
    }
    button = rng.randrange(len(players))

    for hand_no in range(1, N_HANDS + 1):
        seated = [p for p in players if chips[p.seat] > 0]
        if len(seated) <= 1:
            break
        while chips[players[button % 6].seat] <= 0:
            button += 1
        btn_i = seated.index(players[button % 6])
        order = seated[btn_i + 1 :] + seated[: btn_i + 1]
        if len(order) == 2:
            order = [order[1], order[0]]
        deck = [r + s for r in RANKS for s in SUITS]
        rng.shuffle(deck)
        hole = {p.seat: [deck.pop(), deck.pop()] for p in order}
        board: list[str] = []
        folded: set[int] = set()
        contrib = {p.seat: 0 for p in order}
        hand_vpip: set[int] = set()
        for p in order:
            stats["hands"][p.seat] += 1

        btn_label = players[button % 6].label
        ctx.phase(T("phase", n=hand_no, label=btn_label))
        stack_line = sep.join(T("short", seat=p.seat, n=chips[p.seat]) for p in order)
        ctx.board(
            T("board_title", n=hand_no),
            T("board_text", stacks=stack_line),
            private={s: T("your_cards", cards=cards_str(h)) for s, h in hole.items()},
        )
        log.append(T("log_hand", n=hand_no, label=btn_label, stacks=stack_line))

        def post(p, amt):
            amt = min(amt, chips[p.seat])
            chips[p.seat] -= amt
            contrib[p.seat] += amt
            return amt

        street_bet = {p.seat: 0 for p in order}
        sb_p, bb_p = order[0], order[1]
        street_bet[sb_p.seat] = post(sb_p, SB)
        street_bet[bb_p.seat] = post(bb_p, BB)
        log.append(T("log_blinds", sb=sb_p.label, sba=street_bet[sb_p.seat], bb=bb_p.label, bba=street_bet[bb_p.seat]))

        for street in STREETS:
            if street == "Flop":
                board += [deck.pop(), deck.pop(), deck.pop()]
            elif street in ("Turn", "River"):
                board.append(deck.pop())
            if street != "Pre-flop":
                street_bet = {p.seat: 0 for p in order}
                ctx.announce(
                    T("street_ann", street=sname(street), board=cards_str(board), pot=sum(contrib.values())), "info"
                )
                log.append(T("log_street", street=sname(street), board=cards_str(board), pot=sum(contrib.values())))
            live = [p for p in order if p.seat not in folded]
            if len(live) <= 1:
                break
            can_act = [p for p in live if chips[p.seat] > 0]
            if len(can_act) <= 1 and max(street_bet.values()) <= street_bet.get(can_act[0].seat if can_act else 0, 0):
                continue
            current = max(street_bet.values())
            min_raise = BB
            raises = 0
            start = 2 % len(order) if street == "Pre-flop" else 0
            seq = order[start:] + order[:start]
            pending = [p for p in seq if p.seat not in folded and chips[p.seat] > 0]
            while pending:
                p = pending.pop(0)
                if p.seat in folded or chips[p.seat] == 0:
                    continue
                if len([x for x in order if x.seat not in folded]) <= 1:
                    break
                to_call = current - street_bet[p.seat]
                max_to = street_bet[p.seat] + chips[p.seat]
                min_to = min(current + min_raise, max_to)
                can_raise = raises < MAX_RAISES and max_to > current
                opts = ["fold"] + (["check"] if to_call == 0 else ["call"]) + (["raise"] if can_raise else [])
                pot = sum(contrib.values())
                st = T(
                    "state",
                    n=hand_no,
                    street=sname(street),
                    cards=cards_str(hole[p.seat]),
                    board=cards_str(board),
                    pot=pot,
                    stack=chips[p.seat],
                    to_call=min(to_call, chips[p.seat]),
                    raise_txt=T("raise_range", lo=min_to, hi=max_to) if can_raise else "",
                    stacks=sep.join(
                        T("short", seat=x.seat, n=chips[x.seat]) + (T("folded") if x.seat in folded else "")
                        for x in order
                    ),
                )

                def validate(o, opts=opts, min_to=min_to, max_to=max_to):
                    a = str(o.get("action", "")).lower().strip()
                    if a not in opts:
                        return T("err_action", opts=opts)
                    if a == "raise" and to_int(o.get("amount")) is None:
                        return T("err_raise", lo=min_to, hi=max_to)
                    return None

                user = ctx.prompt(
                    log,
                    "poker_turn",
                    T("task", opts=", ".join(opts)),
                    {
                        "action": " | ".join(f'"{x}"' for x in opts),
                        "amount": T("r_amount"),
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
                    fallback=lambda opts=opts: {
                        "thought": "(fallback)",
                        "action": "check" if "check" in opts else "fold",
                    },
                    phase=f"h{hand_no}_{street}",
                    form=form(
                        f_choice("action", T("f_action"), opts),
                        f_number("amount", T("f_amount", lo=min_to, hi=max_to), min_to, max_to, optional=True),
                        f_text("say", T("f_say"), 15, optional=True),
                        context=st,
                        submit=T("submit"),
                    ),
                )
                a = str(o["action"]).lower().strip()
                say = clip(o.get("say"), 18)
                th = clip(o.get("thought"), 70)
                if a == "fold":
                    folded.add(p.seat)
                    stats["folds"][p.seat] += 1
                    txt = T("a_fold")
                elif a in ("check", "call"):
                    amt = post(p, to_call)
                    street_bet[p.seat] += amt
                    if amt:
                        stats["calls"][p.seat] += 1
                    txt = (
                        T("a_check")
                        if amt == 0
                        else (T("a_call", amt=amt) + (T("allin") if chips[p.seat] == 0 else ""))
                    )
                else:
                    target = max(min_to, min(max_to, to_int(o["amount"])))
                    amt = post(p, target - street_bet[p.seat])
                    street_bet[p.seat] += amt
                    if street_bet[p.seat] > current:
                        min_raise = max(min_raise, street_bet[p.seat] - current)
                        current = street_bet[p.seat]
                        raises += 1
                        pending = [
                            x
                            for x in seq[seq.index(p) + 1 :] + seq[: seq.index(p)]
                            if x.seat not in folded and chips[x.seat] > 0
                        ]
                    stats["raises"][p.seat] += 1
                    txt = T("a_raise", amt=street_bet[p.seat]) + (T("allin") if chips[p.seat] == 0 else "")
                if street == "Pre-flop" and (a == "raise" or (a == "call" and amt > 0)):
                    hand_vpip.add(p.seat)
                ctx.act(p.seat, sname(street), txt, say=say, thought=th)
                log.append(T("log_act", label=p.label, txt=txt) + (T("log_says", say=say) if say else ""))
            if len([x for x in order if x.seat not in folded]) <= 1:
                break

        live = [p for p in order if p.seat not in folded]
        if len(live) == 1:
            w = live[0]
            pot = sum(contrib.values())
            chips[w.seat] += pot
            stats["pots_won"][w.seat] += 1
            ctx.announce(T("win_fold", label=w.label, pot=pot), "good")
            log.append(T("log_win_fold", label=w.label, pot=pot))
        else:
            while len(board) < 5:
                board.append(deck.pop())
            ranks = {p.seat: best_hand(hole[p.seat] + board) for p in live}
            for p in live:
                stats["showdowns"][p.seat] += 1
            shown = " | ".join(
                T("shown_item", seat=p.seat, cards=cards_str(hole[p.seat]), cat=cat(ranks[p.seat][0])) for p in live
            )
            ctx.announce(T("showdown", board=cards_str(board), shown=shown), "info")
            log.append(T("log_showdown", board=cards_str(board), shown=shown))
            levels = sorted(set(v for v in contrib.values() if v > 0))
            prev = 0
            winners_all = set()
            for lvl in levels:
                amount = sum(min(c, lvl) - min(c, prev) for c in contrib.values())
                eligible = [p for p in live if contrib[p.seat] >= lvl]
                prev = lvl
                if not eligible or amount == 0:
                    continue
                best = max(ranks[p.seat] for p in eligible)
                ws = [p for p in eligible if ranks[p.seat] == best]
                share, rem = divmod(amount, len(ws))
                for i, w in enumerate(ws):
                    chips[w.seat] += share + (1 if i < rem else 0)
                    winners_all.add(w.seat)
            for s in winners_all:
                stats["showdown_wins"][s] += 1
                stats["pots_won"][s] += 1
            ctx.announce(
                "💰 " + sep.join(T("win_with", label=ctx.label(s), cat=cat(ranks[s][0])) for s in sorted(winners_all)),
                "good",
            )
            log.append(T("log_winners", labels=sep.join(ctx.label(s) for s in sorted(winners_all))))
        for s in hand_vpip:
            stats["vpip"][s] += 1
        button += 1

    scores = {p.seat: float(chips[p.seat]) for p in players}
    ctx.scores(T("scores"), scores)
    results = score_results(players, scores)
    best = [s for s, r in results.items() if r["won"]]
    winner = ", ".join(ctx.label(s) for s in best)
    reason = T("end", hands=N_HANDS)
    ctx.emit({"t": "end", "winner": winner, "reason": reason})
    return {
        "winner": winner,
        "end_reason": reason,
        "player_results": results,
        "extra": stats,
    }


def extra_stats(records: list[dict]) -> dict:
    from collections import defaultdict

    S = defaultdict(lambda: defaultdict(float))
    for rec in records:
        ex = rec.get("extra", {})
        for p in rec["players"]:
            s, k = str(p["seat"]), p["model_name"]
            for key in ("hands", "vpip", "raises", "calls", "folds", "showdowns", "showdown_wins"):
                S[k][key] += ex.get(key, {}).get(s, 0)
            S[k]["chips"] += rec["player_results"][s]["score"] if s in rec["player_results"] else 0
            S[k]["games"] += 1
    r = lambda a, b: round(a / b, 3) if b else None
    return {
        m: {
            "avg_chips": round(s["chips"] / s["games"]) if s["games"] else None,
            "vpip": r(s["vpip"], s["hands"]),
            "aggression": round(s["raises"] / s["calls"], 2) if s["calls"] else None,
            "fold_rate": r(s["folds"], s["hands"]),
            "showdown_win_rate": r(s["showdown_wins"], s["showdowns"]),
        }
        for m, s in S.items()
    }
