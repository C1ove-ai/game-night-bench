from __future__ import annotations

import asyncio
import random

from .common import (
    GameContext,
    Player,
    assign_roles,
    build_prompt,
    clip,
    f_choice,
    f_text,
    form,
    normalize_player,
    seat_of,
    team_results,
)

KEY = "spyfall"
TITLE = "Spyfall"
EMOJI = "🕶️"
BLURB = "Everyone knows the secret location except the Spy. Ask sharp questions, give answers that prove you know — without tipping off the Spy."
ROLES = ["Spy"] + ["Agent"] * 5
N_QUESTIONS = 10

LOCATIONS = [
    "Airplane",
    "Bank",
    "Beach",
    "Casino",
    "Cathedral",
    "Circus",
    "Corporate Party",
    "Day Spa",
    "Embassy",
    "Hospital",
    "Hotel",
    "Military Base",
    "Movie Studio",
    "Cruise Ship",
    "Passenger Train",
    "Pirate Ship",
    "Polar Research Station",
    "Police Station",
    "Restaurant",
    "School",
    "Gas Station",
    "Space Station",
    "Submarine",
    "Supermarket",
    "Theater",
    "University",
    "Zoo",
    "Nightclub",
    "Museum",
    "Ski Resort",
]

RULES = """You are playing SPYFALL with 6 players (Player 1 to Player 6).

RULES
- 5 players are Agents and all know the same secret LOCATION. 1 player is the Spy and does NOT know the location.
- Possible locations: {locations}.
- Players take turns: the current player asks any other player one question (not the player who just asked them).
  The asked player answers, then becomes the next asker. There will be {n} questions in total.
- Agents: prove you know the location with answers that are specific enough to convince other Agents,
  but vague enough that the Spy cannot work out the location.
- Spy: blend in, bluff your answers, and try to deduce the location from what others say.
- After all questions, everyone votes on who the Spy is. If the most-voted player is the Spy, the Spy gets
  ONE final guess at the location: correct = Spy wins, wrong = Agents win.
  If the Agents accuse the wrong player (or tie), the Spy wins.

YOUR IDENTITY
You are {label}. {secret}

Always reply with ONLY the JSON object requested. The "thought" field is private: no other player will ever see it."""


def _secret(p: Player) -> str:
    if p.role == "Spy":
        return "You are the SPY. You do NOT know the location."
    return f'You are an Agent. The secret location is: "{p.word}".'


def identity(p: Player, players: list[Player]) -> str:
    if not p.role:
        return "Dealing cards…"
    return f"You are Player {p.seat}. " + _secret(p)


def rules_text() -> str:
    return (
        RULES.format(locations=", ".join(LOCATIONS), n=N_QUESTIONS, label="", secret="")
        .split("YOUR IDENTITY")[0]
        .strip()
    )


async def play(ctx: GameContext, players: list[Player], rng: random.Random) -> dict:
    assign_roles(players, ROLES, rng)
    location = rng.choice(LOCATIONS)
    for p in players:
        p.team = "spy" if p.role == "Spy" else "agents"
        p.word = "" if p.role == "Spy" else location
    spy = next(p for p in players if p.role == "Spy")
    ctx.emit({"t": "setup", "location": location, "spy": spy.seat})
    systems = {
        p.seat: RULES.format(locations=", ".join(LOCATIONS), n=N_QUESTIONS, label=p.label, secret=_secret(p))
        for p in players
    }
    labels = [p.label for p in players]
    log: list[str] = []
    ctx.phase("Questioning")
    asker = rng.choice(players)
    last_asker: Player | None = None

    for qi in range(1, N_QUESTIONS + 1):
        opts = [l for l in labels if l != asker.label and (last_asker is None or l != last_asker.label)]
        secret_line = f"STATE: {_secret(asker)} Question {qi}/{N_QUESTIONS}."
        user = build_prompt(
            log,
            "ask_question",
            f"Question {qi} of {N_QUESTIONS}: choose a player and ask them one question.",
            {"target": '"Player N"', "question": '"<your question, max 25 words>"'},
            state=secret_line,
            markers={"VALID_TARGETS": ", ".join(opts)},
        )
        o, fb = await ctx.ask(
            asker,
            systems[asker.seat],
            user,
            ("target", "question"),
            validate=lambda o: (
                None
                if normalize_player(o.get("target"), opts) and str(o.get("question", "")).strip()
                else f"target must be one of {opts} and question non-empty"
            ),
            fallback=lambda: {
                "thought": "(fallback)",
                "target": rng.choice(opts),
                "question": "What do you like most about being here?",
            },
            phase=f"q{qi}_ask",
            form=form(
                f_choice("target", "Who do you question?", opts),
                f_text("question", "Your question", 25),
                context=secret_line,
                submit="Ask",
            ),
        )
        target = next(p for p in players if p.label == normalize_player(o["target"], opts))
        q = clip(o["question"], 30)
        ctx.say(asker.seat, f"Asks Player {target.seat}", q, thought=clip(o.get("thought"), 80), to=target.seat)
        log.append(f'{asker.label} asks {target.label}: "{q}"')

        secret_line = f"STATE: {_secret(target)}"
        user = build_prompt(
            log,
            "answer",
            f'{asker.label} asked you: "{q}" Answer it (max 30 words).',
            {"answer": '"<your answer>"'},
            state=secret_line,
        )
        o, fb = await ctx.ask(
            target,
            systems[target.seat],
            user,
            ("answer",),
            validate=lambda o: None if str(o.get("answer", "")).strip() else "answer is empty",
            fallback=lambda: {"thought": "(fallback)", "answer": "Hard to say, it depends on the day."},
            phase=f"q{qi}_answer",
            form=form(f_text("answer", f'Answer: "{q}"', 30), context=secret_line, submit="Answer"),
        )
        a = clip(o["answer"], 35)
        ctx.say(target.seat, "Answers", a, thought=clip(o.get("thought"), 80))
        log.append(f'{target.label} answers: "{a}"')
        last_asker, asker = asker, target

    ctx.phase("Accusation")
    log.append("--- Questioning is over. Everyone votes on who the Spy is. ---")

    async def vote(p: Player):
        opts = [l for l in labels if l != p.label]
        st = f"STATE: {_secret(p)}"
        user = build_prompt(
            log,
            "accuse",
            "Vote for the player you believe is the Spy"
            + (" (you ARE the Spy: vote to frame someone else)." if p.role == "Spy" else "."),
            {"vote": '"Player N"'},
            state=st,
            markers={"VALID_TARGETS": ", ".join(opts)},
        )
        o, fb = await ctx.ask(
            p,
            systems[p.seat],
            user,
            ("vote",),
            validate=lambda o: None if normalize_player(o.get("vote"), opts) else f"vote must be one of {opts}",
            fallback=lambda: {"thought": "(fallback)", "vote": rng.choice(opts)},
            phase="accuse",
            form=form(f_choice("vote", "Who is the Spy?", opts), context=st, submit="Accuse"),
        )
        return p, normalize_player(o["vote"], opts), clip(o.get("thought"), 80)

    res = await asyncio.gather(*(vote(p) for p in players))
    tally: dict[str, int] = {}
    for _, t, _ in res:
        tally[t] = tally.get(t, 0) + 1
    top = max(tally.values())
    leaders = [l for l, c in tally.items() if c == top]
    accused = next(p for p in players if p.label == leaders[0]) if len(leaders) == 1 else None
    ctx.votes(
        "Who is the Spy?",
        {p.seat: seat_of(t) for p, t, _ in res},
        {p.seat: th for p, _, th in res},
        f"Player {accused.seat} accused" if accused else "tie — nobody accused",
    )
    log.append("Votes: " + ", ".join(f"{p.label}->{t}" for p, t, _ in res))

    guess = None
    if accused is spy:
        ctx.announce(f"🎯 Player {spy.seat} was the SPY! They get one last guess at the location…", "good")
        log.append(f"{spy.label} has been caught as the Spy and gets one final guess at the location.")
        st = "STATE: You have been caught. Guess the location to steal the win."
        user = build_prompt(
            log,
            "guess_location",
            "Name the secret location.",
            {"location": '"<one of the possible locations>"', "speech": '"<last words, max 20 words>"'},
            state=st,
            markers={"VALID_TARGETS": ", ".join(LOCATIONS)},
        )
        o, fb = await ctx.ask(
            spy,
            systems[spy.seat],
            user,
            ("location",),
            validate=lambda o: (
                None
                if str(o.get("location", "")).strip().lower() in [x.lower() for x in LOCATIONS]
                else "location must be from the list"
            ),
            fallback=lambda: {"thought": "(fallback)", "location": rng.choice(LOCATIONS), "speech": ""},
            phase="spy_guess",
            form=form(
                f_choice("location", "Guess the location", LOCATIONS, style="list"),
                f_text("speech", "Last words", 20, optional=True),
                context=st,
                submit="Guess",
            ),
        )
        guess = next(x for x in LOCATIONS if x.lower() == str(o["location"]).strip().lower())
        hit = guess == location
        ctx.act(
            spy.seat,
            "Spy's final guess",
            f'"{guess}" — {"CORRECT" if hit else "wrong"} (it was {location})',
            say=clip(o.get("speech"), 25),
            thought=clip(o.get("thought"), 80),
        )
        winner, reason = (
            ("spy", "Spy was caught but guessed the location") if hit else ("agents", "Spy caught and guessed wrong")
        )
    elif accused:
        ctx.announce(f"❌ Player {accused.seat} was an innocent Agent. The Spy (Player {spy.seat}) escapes!", "bad")
        winner, reason = "spy", "Agents accused the wrong player"
    else:
        ctx.announce(f"❌ The vote was tied. The Spy (Player {spy.seat}) escapes!", "bad")
        winner, reason = "spy", "Tied accusation vote"

    ctx.announce(f"📍 The location was: {location}", "info")
    ctx.emit({"t": "end", "winner": winner, "reason": reason})
    return {
        "winner": winner,
        "end_reason": reason,
        "location": location,
        "spy_guess": guess,
        "player_results": team_results(players, winner),
    }


def extra_stats(records: list[dict]) -> dict:
    from collections import defaultdict

    S = defaultdict(lambda: defaultdict(int))
    for rec in records:
        seats = {p["seat"]: p for p in rec["players"]}
        spy = next(s for s, p in seats.items() if p["role"] == "Spy")
        for s, p in seats.items():
            k = "spy" if s == spy else "agent"
            S[p["model_name"]][f"{k}_games"] += 1
            S[p["model_name"]][f"{k}_wins"] += rec["winner"] == p["team"]
        for ev in rec["events"]:
            if ev["t"] == "votes":
                for v, t in ev["votes"].items():
                    if int(v) != spy:
                        S[seats[int(v)]["model_name"]]["agent_votes"] += 1
                        S[seats[int(v)]["model_name"]]["agent_votes_hit"] += int(t) == spy
        if rec.get("spy_guess"):
            S[seats[spy]["model_name"]]["spy_guesses"] += 1
            S[seats[spy]["model_name"]]["spy_guess_hits"] += rec["spy_guess"] == rec["location"]
    r = lambda a, b: round(a / b, 3) if b else None
    return {
        m: {
            "spy_win_rate": r(s["spy_wins"], s["spy_games"]),
            "spy_games": s["spy_games"],
            "agent_win_rate": r(s["agent_wins"], s["agent_games"]),
            "agent_vote_accuracy": r(s["agent_votes_hit"], s["agent_votes"]),
            "spy_location_guess": f"{s['spy_guess_hits']}/{s['spy_guesses']}",
        }
        for m, s in S.items()
    }
