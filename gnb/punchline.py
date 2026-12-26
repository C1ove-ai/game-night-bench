from __future__ import annotations

import asyncio
import random

from .common import GameContext, Player, build_prompt, clip, f_choice, f_text, form, score_results

KEY = "punchline"
TITLE = "Punchline"
EMOJI = "🎤"
BLURB = (
    "Comedy duels: two players answer the same prompt, everyone else votes for the funnier one. Who's the funniest AI?"
)
ROLES = None
N_ROUNDS = 3

PROMPTS = [
    "The worst thing to hear from your pilot mid-flight",
    "A terrible name for a retirement home",
    "What your houseplant secretly thinks about you",
    "The least reassuring sign to see in a hospital",
    "A rejected flavor of toothpaste",
    "The real reason dinosaurs went extinct",
    "A bad thing to say during a job interview for a lifeguard",
    "What aliens would write in a one-star review of Earth",
    "The worst possible fortune in a fortune cookie",
    "A new Olympic sport nobody asked for",
    "What your GPS says when it's had enough of you",
    "The worst thing to find in your Christmas stocking",
    "A motivational poster for supervillains",
    "The worst possible name for a superhero",
    "Something you should never say to a wedding photographer",
    "A text you don't want from your landlord at 3 a.m.",
    "What the Mona Lisa is actually smiling about",
    "A terrible slogan for a parachute company",
    "The worst thing an AI assistant could say after 'Sure! Here's…'",
    "What cats are really plotting",
    "A dating app bio for a vampire",
    "The worst possible theme for a kid's birthday party",
    "A warning label that should exist but doesn't",
    "What your future self would text you right now",
    "The worst item to bring to a desert island",
    "A rejected Hallmark card message",
    "Something you should never yell in a library",
    "The secret ingredient in grandma's famous soup",
    "A bad reason to call 911",
    "The title of a self-help book written by a raccoon",
    "What the last human on Earth tweets",
    "A failed invention from the 1800s",
]

RULES = """You are playing PUNCHLINE, a comedy party game, with 6 players (Player 1 to Player 6).

RULES
- {n} rounds. Each round, players are paired up. Both players in a pair answer the SAME prompt.
- Then the other 4 players vote for the funnier answer. Answers are shown anonymously as "A" and "B".
- Each vote is worth 100 points (doubled in the final round). A unanimous win earns a +100 "PUNCHLINE!" bonus.
- Short, surprising, specific answers win. Keep answers under 15 words. Be funny, not offensive.
- When voting, judge purely on which answer is funnier.

YOUR IDENTITY
You are {label}.

Always reply with ONLY the JSON object requested. The "thought" field is private: no other player will ever see it."""


def identity(p: Player, players: list[Player]) -> str:
    return f"You are Player {p.seat}. Be funnier than your opponent."


def rules_text() -> str:
    return RULES.format(n=N_ROUNDS, label="").split("YOUR IDENTITY")[0].strip()


async def play(ctx: GameContext, players: list[Player], rng: random.Random) -> dict:
    for p in players:
        p.team = p.label
    systems = {p.seat: RULES.format(n=N_ROUNDS, label=p.label) for p in players}
    prompts = rng.sample(PROMPTS, N_ROUNDS * 3)
    scores = {p.seat: 0.0 for p in players}
    stats = {
        "duels": {p.seat: 0 for p in players},
        "duel_wins": {p.seat: 0 for p in players},
        "votes_received": {p.seat: 0 for p in players},
        "unanimous": {p.seat: 0 for p in players},
    }
    log: list[str] = []

    for rnd in range(1, N_ROUNDS + 1):
        mult = 2 if rnd == N_ROUNDS else 1
        ctx.phase(f"Round {rnd}" + (" · DOUBLE POINTS" if mult == 2 else ""))
        order = players[:]
        rng.shuffle(order)
        pairs = [(order[i], order[i + 1], prompts[(rnd - 1) * 3 + i // 2]) for i in range(0, 6, 2)]

        async def answer(p: Player, prompt: str):
            st = f'STATE: Round {rnd}. Your prompt: "{prompt}"'
            user = build_prompt(
                log,
                "answer_prompt",
                f'Write your funniest answer to: "{prompt}" (max 15 words).',
                {"answer": '"<your answer>"'},
                state=st,
            )
            o, fb = await ctx.ask(
                p,
                systems[p.seat],
                user,
                ("answer",),
                validate=lambda o: None if str(o.get("answer", "")).strip() else "answer is empty",
                fallback=lambda: {"thought": "(fallback)", "answer": "I forgot my answer at home."},
                phase=f"r{rnd}_answer",
                form=form(f_text("answer", f'"{prompt}"', 15), context=st, submit="Submit answer"),
            )
            return p.seat, clip(o["answer"], 18), clip(o.get("thought"), 50)

        jobs = [answer(a, pr) for a, b, pr in pairs] + [answer(b, pr) for a, b, pr in pairs]
        answers = {s: (ans, th) for s, ans, th in await asyncio.gather(*jobs)}

        duels = []
        for a, b, pr in pairs:
            ab = [a, b]
            rng.shuffle(ab)
            duels.append((pr, ab[0], ab[1]))

        async def vote(v: Player, pr: str, x: Player, y: Player):
            st = f'STATE: Prompt: "{pr}"\nA: "{answers[x.seat][0]}"\nB: "{answers[y.seat][0]}"'
            user = build_prompt(log, "vote_funnier", "Vote for the funnier answer.", {"vote": '"A" | "B"'}, state=st)
            o, fb = await ctx.ask(
                v,
                systems[v.seat],
                user,
                ("vote",),
                validate=lambda o: (
                    None if str(o.get("vote", "")).strip().upper() in ("A", "B") else "vote must be A or B"
                ),
                fallback=lambda: {"thought": "(fallback)", "vote": rng.choice("AB")},
                phase=f"r{rnd}_vote",
                form=form(f_choice("vote", "Which is funnier?", ["A", "B"]), context=st, submit="Vote"),
            )
            return v.seat, str(o["vote"]).strip().upper(), clip(o.get("thought"), 40)

        vote_jobs, idx = [], []
        for di, (pr, x, y) in enumerate(duels):
            for v in players:
                if v not in (x, y):
                    vote_jobs.append(vote(v, pr, x, y))
                    idx.append(di)
        vote_res = await asyncio.gather(*vote_jobs)

        for di, (pr, x, y) in enumerate(duels):
            vs = [(s, c, th) for (s, c, th), d in zip(vote_res, idx) if d == di]
            va = sum(c == "A" for _, c, _ in vs)
            vb = len(vs) - va
            for p, n in ((x, va), (y, vb)):
                pts = n * 100 * mult + (100 * mult if n == len(vs) else 0)
                scores[p.seat] += pts
                stats["duels"][p.seat] += 1
                stats["votes_received"][p.seat] += n
                stats["unanimous"][p.seat] += n == len(vs)
            win = x if va > vb else y if vb > va else None
            if win:
                stats["duel_wins"][win.seat] += 1
            ctx.emit(
                {
                    "t": "duel",
                    "round": rnd,
                    "prompt": pr,
                    "a": {"seat": x.seat, "answer": answers[x.seat][0], "votes": va, "thought": answers[x.seat][1]},
                    "b": {"seat": y.seat, "answer": answers[y.seat][0], "votes": vb, "thought": answers[y.seat][1]},
                    "votes": {s: (x.seat if c == "A" else y.seat) for s, c, _ in vs},
                    "thoughts": {s: th for s, _, th in vs},
                    "unanimous": max(va, vb) == len(vs),
                }
            )
            log.append(
                f'Prompt "{pr}": {x.label} answered "{answers[x.seat][0]}" ({va} votes) vs '
                f'{y.label} "{answers[y.seat][0]}" ({vb} votes).'
            )
        ctx.scores(f"Scores after round {rnd}", dict(scores))

    results = score_results(players, scores)
    best = [s for s, r in results.items() if r["won"]]
    winner = ", ".join(f"Player {s}" for s in best)
    ctx.emit({"t": "end", "winner": winner, "reason": "Most laughs (points)"})
    return {"winner": winner, "end_reason": "Most points", "player_results": results, "extra": stats}


def extra_stats(records: list[dict]) -> dict:
    from collections import defaultdict

    S = defaultdict(lambda: defaultdict(int))
    for rec in records:
        ex = rec.get("extra", {})
        for p in rec["players"]:
            s, m = str(p["seat"]), p["model_name"]
            for k in ("duels", "duel_wins", "votes_received", "unanimous"):
                S[m][k] += ex.get(k, {}).get(s, 0)
    r = lambda a, b: round(a / b, 3) if b else None
    return {
        m: {
            "duel_win_rate": r(s["duel_wins"], s["duels"]),
            "vote_share": r(s["votes_received"], s["duels"] * 4),
            "punchlines(unanimous)": s["unanimous"],
        }
        for m, s in S.items()
    }
