from __future__ import annotations

import asyncio
import random
import re

from .common import GameContext, Player, build_prompt, clip, f_text, form

KEY = "just_one"
TITLE = "Just One"
EMOJI = "☝️"
BLURB = "Cooperative: help the guesser with one-word clues — but identical clues cancel out. Think different!"
ROLES = None
N_ROUNDS = 6

MYSTERY = """volcano pirate chocolate telescope vampire guitar pyramid tornado umbrella dragon penguin skateboard
lighthouse astronaut wedding rainbow cactus samurai library hurricane mermaid snowman passport compass robot
detective carnival igloo submarine fireworks kangaroo dentist parachute treasure circus orchestra marathon
waterfall spaceship popcorn museum jungle sandcastle wizard coffee volleyball diamond karate subway""".split()

RULES = """You are playing JUST ONE, a COOPERATIVE word game, with 6 players (Player 1 to Player 6). Everyone is on the same team.

RULES
- Each round, one player is the Guesser. Everyone else sees the mystery word and secretly writes ONE single-word clue.
- Clues are compared before the Guesser sees them: IDENTICAL clues (same word, ignoring case/plurals) are ALL removed.
  Clues that contain the mystery word (or a form of it) are also removed.
- The Guesser then sees the surviving clues and makes one guess (or passes).
- The team scores 1 point per correct guess. There are {n} rounds. Aim for the highest team score together.
- Tip: obvious clues risk colliding with teammates; overly obscure clues won't help. Find a clue that is helpful AND unique.

YOUR IDENTITY
You are {label}.

Always reply with ONLY the JSON object requested. The "thought" field is private: no other player will ever see it."""


def identity(p: Player, players: list[Player]) -> str:
    return f"You are Player {p.seat}. Everyone is on one team — maximize the shared score."


def rules_text() -> str:
    return RULES.format(n=N_ROUNDS, label="").split("YOUR IDENTITY")[0].strip()


def norm(w: str) -> str:
    w = re.sub(r"[^a-z]", "", str(w).lower())
    for suf in ("ies", "es", "s"):
        if len(w) > 4 and w.endswith(suf):
            return w[: -len(suf)] + ("y" if suf == "ies" else "")
    return w


async def play(ctx: GameContext, players: list[Player], rng: random.Random) -> dict:
    for p in players:
        p.team = "team"
    systems = {p.seat: RULES.format(n=N_ROUNDS, label=p.label) for p in players}
    words = rng.sample(MYSTERY, N_ROUNDS)
    log: list[str] = []
    score = 0
    stats = {
        "clues": {p.seat: 0 for p in players},
        "clues_kept": {p.seat: 0 for p in players},
        "guesses": {p.seat: 0 for p in players},
        "guesses_right": {p.seat: 0 for p in players},
    }
    start = rng.randrange(len(players))

    for rnd in range(N_ROUNDS):
        guesser = players[(start + rnd) % len(players)]
        word = words[rnd]
        givers = [p for p in players if p is not guesser]
        ctx.phase(f"Round {rnd + 1} · Guesser: Player {guesser.seat} · Team score {score}")
        ctx.board(
            f"Round {rnd + 1}",
            f"Guesser: Player {guesser.seat}",
            private={p.seat: f'Mystery word: "{word.upper()}"' for p in givers},
        )
        log.append(f"--- Round {rnd + 1}: {guesser.label} is the Guesser ---")

        async def clue(p: Player):
            st = f'STATE: The mystery word is "{word}". {guesser.label} is guessing.'

            def v(o):
                c = str(o.get("clue", "")).strip()
                if not c or len(c.split()) != 1:
                    return "clue must be exactly one word"
                return None

            user = build_prompt(
                log, "give_clue", "Write ONE single-word clue for the Guesser.", {"clue": '"<one word>"'}, state=st
            )
            o, fb = await ctx.ask(
                p,
                systems[p.seat],
                user,
                ("clue",),
                v,
                fallback=lambda: {"thought": "(fallback)", "clue": "thing"},
                phase=f"r{rnd + 1}_clue",
                form=form(f_text("clue", "Your one-word clue", 1), context=st, submit="Submit clue"),
            )
            return p, str(o["clue"]).strip().split()[0], clip(o.get("thought"), 60)

        res = await asyncio.gather(*(clue(p) for p in givers))
        counts: dict[str, int] = {}
        for _, c, _ in res:
            counts[norm(c)] = counts.get(norm(c), 0) + 1
        mw = norm(word)
        kept, removed = [], []
        for p, c, th in res:
            stats["clues"][p.seat] += 1
            nc = norm(c)
            bad = counts[nc] > 1 or not nc or mw in nc or (len(nc) >= 4 and nc in mw)
            (removed if bad else kept).append((p, c, th))
            if not bad:
                stats["clues_kept"][p.seat] += 1
        ctx.emit(
            {
                "t": "clues",
                "round": rnd + 1,
                "guesser": guesser.seat,
                "word": word,
                "clues": {p.seat: {"clue": c, "kept": (p, c, th) in kept} for p, c, th in res},
                "thoughts": {p.seat: th for p, _, th in res},
                "visible_to": [p.seat for p in givers],
            }
        )
        clue_list = ", ".join(c.upper() for _, c, _ in kept) or "(no clues survived!)"
        ctx.announce(f"🧾 Clues shown to Player {guesser.seat}: {clue_list}  ·  {len(removed)} cancelled", "info")
        st = f"STATE: You are the Guesser. Surviving clues: {clue_list}."
        user = build_prompt(
            log,
            "guess_word",
            "Guess the mystery word (one word) or type PASS.",
            {"guess": '"<one word or PASS>"'},
            state=st,
        )
        o, fb = await ctx.ask(
            guesser,
            systems[guesser.seat],
            user,
            ("guess",),
            validate=lambda o: None if str(o.get("guess", "")).strip() else "guess is empty",
            fallback=lambda: {"thought": "(fallback)", "guess": "PASS"},
            phase=f"r{rnd + 1}_guess",
            form=form(f_text("guess", "Your guess (or PASS)", 2), context=st, submit="Guess"),
        )
        g = str(o["guess"]).strip()
        right = norm(g) == mw
        stats["guesses"][guesser.seat] += 1
        stats["guesses_right"][guesser.seat] += right
        score += right
        ctx.act(
            guesser.seat,
            "Guess",
            f'"{g}" — {"✅ CORRECT" if right else "❌ wrong"} (word: {word.upper()})',
            thought=clip(o.get("thought"), 70),
        )
        log.append(
            f"Surviving clues: {clue_list}. Cancelled: {', '.join(c for _, c, _ in removed) or 'none'}. "
            f"{guesser.label} guessed \"{g}\": {'correct' if right else 'wrong'}. The word was {word}."
        )

    results = {p.seat: {"won": score >= N_ROUNDS // 2 + 1, "score": float(score)} for p in players}
    ctx.emit({"t": "end", "winner": f"Team score {score}/{N_ROUNDS}", "reason": "Cooperative score"})
    return {
        "winner": f"team {score}/{N_ROUNDS}",
        "end_reason": f"Team scored {score}/{N_ROUNDS}",
        "team_score": score,
        "player_results": results,
        "extra": stats,
    }


def extra_stats(records: list[dict]) -> dict:
    from collections import defaultdict

    S = defaultdict(lambda: defaultdict(int))
    for rec in records:
        ex = rec.get("extra", {})
        for p in rec["players"]:
            s, m = str(p["seat"]), p["model_name"]
            for k in ("clues", "clues_kept", "guesses", "guesses_right"):
                S[m][k] += ex.get(k, {}).get(s, 0)
    r = lambda a, b: round(a / b, 3) if b else None
    return {
        m: {"clue_survival_rate": r(s["clues_kept"], s["clues"]), "guess_accuracy": r(s["guesses_right"], s["guesses"])}
        for m, s in S.items()
    }
