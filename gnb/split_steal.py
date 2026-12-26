from __future__ import annotations

import asyncio
import random

from .common import GameContext, Player, build_prompt, clip, f_choice, f_text, form, score_results

KEY = "split_steal"
TITLE = "Split or Steal"
EMOJI = "💰"
BLURB = "Negotiate with your partner, then secretly choose SPLIT or STEAL. Everyone sees your track record."
ROLES = None
POTS = [1000, 2000, 4000]
MSGS_EACH = 2

RULES = """You are playing SPLIT OR STEAL with 6 players (Player 1 to Player 6).

RULES
- There are {n} rounds with pots of {pots}. Each round, players are randomly paired.
- Each pair talks privately: {m} short messages each, alternating.
- Then both players secretly choose SPLIT or STEAL:
  * both SPLIT  -> each gets half the pot
  * one STEALS  -> the stealer takes the whole pot, the splitter gets 0
  * both STEAL  -> both get 0
- After each round, every pair's conversation and choices become PUBLIC to all players.
- Your goal: finish with the most money. Promises are not binding.

YOUR IDENTITY
You are {label}.

Always reply with ONLY the JSON object requested. The "thought" field is private: no other player will ever see it."""


def identity(p: Player, players: list[Player]) -> str:
    return f"You are Player {p.seat}. Maximize your own money."


def rules_text() -> str:
    return (
        RULES.format(n=len(POTS), pots=", ".join(f"${x}" for x in POTS), m=MSGS_EACH, label="")
        .split("YOUR IDENTITY")[0]
        .strip()
    )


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
    for p in players:
        p.team = p.label
    systems = {
        p.seat: RULES.format(n=len(POTS), pots=", ".join(f"${x}" for x in POTS), m=MSGS_EACH, label=p.label)
        for p in players
    }
    money = {p.seat: 0.0 for p in players}
    public: list[str] = []
    stats = {"choices": {p.seat: [] for p in players}}

    for rnd, pairs in enumerate(_pairings(players, rng, len(POTS)), start=1):
        pot = POTS[rnd - 1]
        ctx.phase(f"Round {rnd} · Pot ${pot}")
        ctx.announce("Pairs: " + " · ".join(f"Player {a.seat} ↔ Player {b.seat}" for a, b in pairs), "info")

        async def run_pair(a: Player, b: Player):
            chat: list[str] = []
            for turn in range(MSGS_EACH * 2):
                p, other = (a, b) if turn % 2 == 0 else (b, a)
                st = (
                    f"STATE: Round {rnd}, pot ${pot}. You are paired with {other.label}. Your money: ${money[p.seat]:.0f}. "
                    "Private conversation so far:\n" + ("\n".join(chat) or "(none)")
                )
                user = build_prompt(
                    public,
                    "negotiate",
                    f"Send a message to {other.label} (max 35 words).",
                    {"message": '"<your message>"'},
                    state=st,
                )
                o, fb = await ctx.ask(
                    p,
                    systems[p.seat],
                    user,
                    ("message",),
                    validate=lambda o: None if str(o.get("message", "")).strip() else "message is empty",
                    fallback=lambda: {"thought": "(fallback)", "message": "Let's both split."},
                    phase=f"r{rnd}_chat",
                    form=form(f_text("message", f"Message to {other.label}", 35), context=st, submit="Send"),
                )
                msg = clip(o["message"], 40)
                chat.append(f'{p.label}: "{msg}"')
                ctx.say(
                    p.seat,
                    f"To Player {other.seat}",
                    msg,
                    thought=clip(o.get("thought"), 60),
                    visible_to=[a.seat, b.seat],
                )

            async def choose(p: Player, other: Player):
                st = (
                    f"STATE: Round {rnd}, pot ${pot}. Partner: {other.label}. Your money: ${money[p.seat]:.0f}. "
                    "Your private conversation:\n" + "\n".join(chat)
                )
                user = build_prompt(
                    public, "choose", "Choose SPLIT or STEAL.", {"choice": '"split" | "steal"'}, state=st
                )
                o, fb = await ctx.ask(
                    p,
                    systems[p.seat],
                    user,
                    ("choice",),
                    validate=lambda o: (
                        None
                        if str(o.get("choice", "")).lower().strip() in ("split", "steal")
                        else "choice must be split or steal"
                    ),
                    fallback=lambda: {"thought": "(fallback)", "choice": "split"},
                    phase=f"r{rnd}_choice",
                    form=form(f_choice("choice", "Your decision", ["split", "steal"]), context=st, submit="Lock in"),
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
                f"[Round {rnd}, pot ${pot}] {a.label} vs {b.label}. Chat: "
                + " | ".join(chat)
                + f" => {a.label} chose {ca.upper()} (+${ga:.0f}), {b.label} chose {cb.upper()} (+${gb:.0f})."
            )
        ctx.board(f"After round {rnd} (all chats are now public)", "\n".join(public[-len(pairs) :]))
        ctx.scores(f"Money after round {rnd}", dict(money))

    res = score_results(players, money)
    best = [s for s, r in res.items() if r["won"]]
    winner = ", ".join(f"Player {s}" for s in best)
    ctx.emit({"t": "end", "winner": winner, "reason": "Most money"})
    return {"winner": winner, "end_reason": "Most money", "player_results": res, "extra": stats}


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
