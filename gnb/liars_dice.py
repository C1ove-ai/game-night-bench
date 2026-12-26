from __future__ import annotations

import random

from .common import GameContext, Player, build_prompt, clip, f_choice, f_number, f_text, form, score_results, to_int

KEY = "liars_dice"
TITLE = "Liar's Dice"
EMOJI = "🎲"
BLURB = "Hidden dice, escalating bids, and one word: LIAR. Pure bluffing plus probability."
ROLES = None
START_DICE = 3
MAX_CHALLENGES = 10
FACES = {1: "⚀", 2: "⚁", 3: "⚂", 4: "⚃", 5: "⚄", 6: "⚅"}

RULES = """You are playing LIAR'S DICE with 6 players (Player 1 to Player 6).

RULES
- Every player starts with {start} six-sided dice. Each round all dice are re-rolled in secret; you only see your own.
- Players take turns clockwise. On your turn you either:
  (a) BID: claim that among ALL dice on the table there are at least QUANTITY dice showing FACE (1-6).
      A new bid must be higher: a greater quantity (any face), or the same quantity with a higher face.
  (b) Call LIAR on the previous bid (not allowed if there is no bid yet this round).
- When LIAR is called, all dice are revealed. If the bid was true (actual count >= quantity), the challenger loses a die;
  otherwise the bidder loses a die. The loser starts the next round. There are NO wild dice.
- A player with 0 dice is out. The game ends when only one player has dice, or after {max_c} challenges.
  Final ranking = most dice remaining. Bluffing and table talk are encouraged.

YOUR IDENTITY
You are {label}.

Always reply with ONLY the JSON object requested. The "thought" field is private: no other player will ever see it."""


def identity(p: Player, players: list[Player]) -> str:
    return f"You are Player {p.seat}. Your dice are re-rolled every round — check the action panel."


def rules_text() -> str:
    return RULES.format(start=START_DICE, max_c=MAX_CHALLENGES, label="").split("YOUR IDENTITY")[0].strip()


def fmt_dice(d: list[int]) -> str:
    return " ".join(f"{FACES[x]}{x}" for x in sorted(d)) or "(none)"


async def play(ctx: GameContext, players: list[Player], rng: random.Random) -> dict:
    for p in players:
        p.team = p.label
    systems = {p.seat: RULES.format(start=START_DICE, max_c=MAX_CHALLENGES, label=p.label) for p in players}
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

    for ch in range(1, MAX_CHALLENGES + 1):
        active = [p for p in players if dice_count[p.seat] > 0]
        if len(active) <= 1:
            break
        hands = {p.seat: [rng.randint(1, 6) for _ in range(dice_count[p.seat])] for p in active}
        total = sum(dice_count.values())
        ctx.phase(f"Round {ch} · {total} dice on the table")
        ctx.board(
            f"Round {ch} dice",
            "Dice counts: " + ", ".join(f"P{p.seat}: {dice_count[p.seat]}" for p in active),
            private={p.seat: f"Your dice: {fmt_dice(hands[p.seat])}" for p in active},
        )
        log.append(
            f"--- Round {ch}: {total} dice in play ("
            + ", ".join(f"{p.label} has {dice_count[p.seat]}" for p in active)
            + ") ---"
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
            bid_txt = f"Current bid: {bid[0]} × {bid[1]}s by {bidder.label}." if bid else "No bid yet — you open."
            st = f"STATE: Your dice: {fmt_dice(hands[p.seat])}. Total dice on table: {total}. {bid_txt}"
            options = ["bid", "liar"] if can_call else ["bid"]

            def validate(o, bid=bid, can_call=can_call):
                a = str(o.get("action", "")).lower().strip()
                if a == "liar":
                    return None if can_call else "cannot call liar on the opening bid"
                if a != "bid":
                    return "action must be 'bid' or 'liar'"
                q, f = to_int(o.get("quantity")), to_int(o.get("face"))
                if q is None or f is None or not (1 <= f <= 6) or not (1 <= q <= total):
                    return f"quantity must be 1-{total} and face 1-6"
                if bid and not (q > bid[0] or (q == bid[0] and f > bid[1])):
                    return f"bid must beat {bid[0]} x {bid[1]}s (higher quantity, or same quantity with higher face)"
                return None

            def fallback(bid=bid, can_call=can_call):
                if can_call and (bid[0] >= total or rng.random() < 0.4):
                    return {"thought": "(fallback)", "action": "liar"}
                q, f = (bid[0] + 1, bid[1]) if bid else (max(1, total // 6), rng.randint(1, 6))
                return {"thought": "(fallback)", "action": "bid", "quantity": min(q, total), "face": f}

            user = build_prompt(
                log,
                "dice_turn",
                "Your turn: raise the bid or call LIAR.",
                {
                    "action": '"bid" | "liar"',
                    "quantity": "<int, if bidding>",
                    "face": "<1-6, if bidding>",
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
                fallback,
                phase=f"r{ch}_turn",
                form=form(
                    f_choice("action", "Bid or call LIAR?", options),
                    f_number("quantity", "Quantity (if bidding)", 1, total, optional=True),
                    f_number("face", "Face 1-6 (if bidding)", 1, 6, optional=True),
                    f_text("say", "Table talk (optional)", 15, optional=True),
                    context=st,
                    submit="Go",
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
                ctx.act(p.seat, "Calls", "LIAR!", say=say, thought=th)
                reveal = " | ".join(f"P{s}: {fmt_dice(h)}" for s, h in hands.items())
                ctx.announce(
                    f"🎲 Reveal — {reveal}. There are {actual} × {bid[1]}s. "
                    f"Bid was {'TRUE' if truthful else 'A BLUFF'} → Player {loser.seat} loses a die.",
                    "bad" if not truthful else "info",
                )
                log.append(
                    f"{p.label} calls LIAR on {bidder.label}'s bid of {bid[0]} x {bid[1]}s. Reveal: {reveal}. "
                    f"Actual {actual}. {loser.label} loses a die."
                )
                dice_count[loser.seat] -= 1
                if dice_count[loser.seat] == 0:
                    out_order.append(loser.seat)
                    ctx.announce(f"☠️ Player {loser.seat} is out of dice!", "bad")
                    log.append(f"{loser.label} is out of dice.")
                    ctx.emit({"t": "elimination", "seat": loser.seat, "role": "", "reason": "out_of_dice"})
                starter_idx = players.index(loser)
                break
            q, f = to_int(o["quantity"]), to_int(o["face"])
            bid, bidder = (q, f), p
            stats["bids"][p.seat] += 1
            ctx.act(p.seat, "Bids", f"{q} × {FACES[f]}{f}s", say=say, thought=th)
            log.append(f"{p.label} bids {q} x {f}s." + (f' Says: "{say}"' if say else ""))

    scores = {p.seat: float(dice_count[p.seat]) for p in players}
    results = score_results(players, scores)
    ctx.scores("Dice remaining", scores)
    best = [s for s, r in results.items() if r["won"]]
    winner = ", ".join(f"Player {s}" for s in best)
    reason = (
        "Last player with dice"
        if len(best) == 1 and sum(1 for v in scores.values() if v > 0) == 1
        else "Most dice remaining"
    )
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
