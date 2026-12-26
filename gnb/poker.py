from __future__ import annotations

import random
from collections import Counter
from itertools import combinations

from .common import GameContext, Player, build_prompt, clip, f_choice, f_number, f_text, form, score_results, to_int

KEY = "poker"
TITLE = "Texas Hold'em"
EMOJI = "🃏"
BLURB = "No-limit Hold'em with table talk. Read the bluffs, size your bets, take their chips."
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

RULES = """You are playing NO-LIMIT TEXAS HOLD'EM poker with 6 players (Player 1 to Player 6).

RULES
- Everyone starts with {chips} chips. Blinds are {sb}/{bb}. The game lasts {hands} hands (or until one player has all chips).
- Each hand: 2 private hole cards, then betting rounds Pre-flop, Flop (3 cards), Turn (1), River (1).
- On your turn: fold, check (if nothing to call), call, or raise. "raise" means raising TO a total bet amount for this street.
  Going all-in is a raise to your full stack (or a call if you cannot cover the bet). Max {max_r} raises per street.
- Best 5-card hand from your 2 cards + 5 board cards wins the pot. Side pots are handled automatically.
- Final ranking = chip count after the last hand. Table talk and bluffing are allowed.

YOUR IDENTITY
You are {label}.

Always reply with ONLY the JSON object requested. The "thought" field is private: no other player will ever see it."""


def identity(p: Player, players: list[Player]) -> str:
    return f"You are Player {p.seat}. Your hole cards appear on the board panel each hand."


def rules_text() -> str:
    return (
        RULES.format(chips=START_CHIPS, sb=SB, bb=BB, hands=N_HANDS, max_r=MAX_RAISES, label="")
        .split("YOUR IDENTITY")[0]
        .strip()
    )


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
    for p in players:
        p.team = p.label
    systems = {
        p.seat: RULES.format(chips=START_CHIPS, sb=SB, bb=BB, hands=N_HANDS, max_r=MAX_RAISES, label=p.label)
        for p in players
    }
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

        ctx.phase(f"Hand {hand_no} · Button: Player {players[button % 6].seat}")
        stack_line = ", ".join(f"P{p.seat}: {chips[p.seat]}" for p in order)
        ctx.board(
            f"Hand {hand_no}",
            f"Stacks: {stack_line}",
            private={s: f"Your cards: {cards_str(h)}" for s, h in hole.items()},
        )
        log.append(f"=== Hand {hand_no}. Button {players[button % 6].label}. Stacks: {stack_line} ===")

        def post(p, amt):
            amt = min(amt, chips[p.seat])
            chips[p.seat] -= amt
            contrib[p.seat] += amt
            return amt

        street_bet = {p.seat: 0 for p in order}
        sb_p, bb_p = order[0], order[1]
        street_bet[sb_p.seat] = post(sb_p, SB)
        street_bet[bb_p.seat] = post(bb_p, BB)
        log.append(f"{sb_p.label} posts SB {street_bet[sb_p.seat]}, {bb_p.label} posts BB {street_bet[bb_p.seat]}.")

        for street in ("Pre-flop", "Flop", "Turn", "River"):
            if street == "Flop":
                board += [deck.pop(), deck.pop(), deck.pop()]
            elif street in ("Turn", "River"):
                board.append(deck.pop())
            if street != "Pre-flop":
                street_bet = {p.seat: 0 for p in order}
                ctx.announce(f"{street}: {cards_str(board)} · Pot {sum(contrib.values())}", "info")
                log.append(f"--- {street}: {cards_str(board)} (pot {sum(contrib.values())}) ---")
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
                st = (
                    f"STATE: Hand {hand_no}, {street}. Your cards: {cards_str(hole[p.seat])}. Board: {cards_str(board)}. "
                    f"Pot: {pot}. Your stack: {chips[p.seat]}. To call: {min(to_call, chips[p.seat])}. "
                    + (f"Raise to between {min_to} and {max_to} (all-in = {max_to}). " if can_raise else "")
                    + "Stacks: "
                    + ", ".join(f"P{x.seat}: {chips[x.seat]}{' (folded)' if x.seat in folded else ''}" for x in order)
                    + "."
                )

                def validate(o, opts=opts, min_to=min_to, max_to=max_to):
                    a = str(o.get("action", "")).lower().strip()
                    if a not in opts:
                        return f"action must be one of {opts}"
                    if a == "raise" and to_int(o.get("amount")) is None:
                        return f"raise needs an integer amount between {min_to} and {max_to}"
                    return None

                user = build_prompt(
                    log,
                    "poker_turn",
                    f"Your turn. Options: {', '.join(opts)}.",
                    {
                        "action": " | ".join(f'"{x}"' for x in opts),
                        "amount": "<raise-to total, only if raising>",
                        "say": '"<optional table talk, max 15 words>"',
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
                        f_choice("action", "Your move", opts),
                        f_number("amount", f"Raise to ({min_to}-{max_to})", min_to, max_to, optional=True),
                        f_text("say", "Table talk (optional)", 15, optional=True),
                        context=st,
                        submit="Act",
                    ),
                )
                a = str(o["action"]).lower().strip()
                say = clip(o.get("say"), 18)
                th = clip(o.get("thought"), 70)
                if a == "fold":
                    folded.add(p.seat)
                    stats["folds"][p.seat] += 1
                    txt = "folds"
                elif a in ("check", "call"):
                    amt = post(p, to_call)
                    street_bet[p.seat] += amt
                    if amt:
                        stats["calls"][p.seat] += 1
                    txt = "checks" if amt == 0 else (f"calls {amt}" + (" (ALL-IN)" if chips[p.seat] == 0 else ""))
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
                    txt = f"raises to {street_bet[p.seat]}" + (" (ALL-IN)" if chips[p.seat] == 0 else "")
                if street == "Pre-flop" and (a == "raise" or (a == "call" and amt > 0)):
                    hand_vpip.add(p.seat)
                ctx.act(p.seat, street, txt, say=say, thought=th)
                log.append(f"{p.label} {txt}." + (f' Says: "{say}"' if say else ""))
            if len([x for x in order if x.seat not in folded]) <= 1:
                break

        live = [p for p in order if p.seat not in folded]
        if len(live) == 1:
            w = live[0]
            pot = sum(contrib.values())
            chips[w.seat] += pot
            stats["pots_won"][w.seat] += 1
            ctx.announce(f"💰 Player {w.seat} wins {pot} (everyone else folded).", "good")
            log.append(f"{w.label} wins {pot} uncontested.")
        else:
            while len(board) < 5:
                board.append(deck.pop())
            ranks = {p.seat: best_hand(hole[p.seat] + board) for p in live}
            for p in live:
                stats["showdowns"][p.seat] += 1
            shown = " | ".join(f"P{p.seat}: {cards_str(hole[p.seat])} ({CATS[ranks[p.seat][0]]})" for p in live)
            ctx.announce(f"🃏 Showdown on {cards_str(board)} — {shown}", "info")
            log.append(f"Showdown. Board {cards_str(board)}. {shown}")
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
                "💰 " + ", ".join(f"Player {s} wins with {CATS[ranks[s][0]]}" for s in sorted(winners_all)), "good"
            )
            log.append("Winners: " + ", ".join(f"Player {s}" for s in sorted(winners_all)))
        for s in hand_vpip:
            stats["vpip"][s] += 1
        button += 1

    scores = {p.seat: float(chips[p.seat]) for p in players}
    ctx.scores("Final chip counts", scores)
    results = score_results(players, scores)
    best = [s for s, r in results.items() if r["won"]]
    winner = ", ".join(f"Player {s}" for s in best)
    ctx.emit({"t": "end", "winner": winner, "reason": f"Most chips after {N_HANDS} hands"})
    return {
        "winner": winner,
        "end_reason": f"Most chips after {N_HANDS} hands",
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
