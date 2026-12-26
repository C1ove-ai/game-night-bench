from __future__ import annotations

import asyncio
import random
import re

from .common import GameContext, Player, clip, f_choice, f_text, form, normalize_player, team_results

KEY = "undercover"
TITLE = "Who Is the Undercover?"
EMOJI = "🕵️"
BLURB = "Describe your secret word. One player has a different word — nobody knows who, maybe not even them."
ROLES = ["Undercover"] + ["Civilian"] * 5

TABLE_SIZE = 6
MAX_ROUNDS = 5

WORD_PAIRS = [
    ("coffee", "tea"),
    ("piano", "organ"),
    ("Batman", "Spider-Man"),
    ("pizza", "sandwich"),
    ("Netflix", "YouTube"),
    ("lion", "tiger"),
    ("soccer", "rugby"),
    ("iPhone", "iPad"),
    ("beach", "swimming pool"),
    ("wine", "champagne"),
    ("Harry Potter", "The Lord of the Rings"),
    ("airplane", "helicopter"),
    ("dentist", "surgeon"),
    ("umbrella", "raincoat"),
    ("vampire", "zombie"),
    ("chess", "checkers"),
    ("Instagram", "TikTok"),
    ("sushi", "ramen"),
    ("gym", "yoga studio"),
    ("wedding", "birthday party"),
    ("Titanic", "Avatar"),
    ("bicycle", "motorcycle"),
    ("snow", "ice"),
    ("library", "bookstore"),
    ("lipstick", "lip gloss"),
    ("Christmas", "Thanksgiving"),
    ("Mars", "Moon"),
    ("McDonald's", "KFC"),
    ("elevator", "escalator"),
    ("pillow", "blanket"),
    ("ghost", "alien"),
    ("marathon", "sprint"),
    ("honey", "maple syrup"),
    ("subway", "bus"),
    ("Mozart", "Beethoven"),
    ("wolf", "husky"),
    ("cheesecake", "tiramisu"),
    ("email", "text message"),
    ("diamond", "pearl"),
    ("Tesla", "Porsche"),
]

STOPWORDS = {"the", "of", "a", "an", "and"}

RULES = """You are playing the party game "Who Is the Undercover?" with 6 players (Player 1 to Player 6).

RULES
- 5 players are Civilians and received the SAME secret word. 1 player is the Undercover and received a DIFFERENT but related word.
- Nobody is told their role. You only know your own word. Use the other players' descriptions to work out whether YOU might be the Undercover.
- Each round, every remaining player gives ONE short public description of their word (max 20 words).
- You must NOT say your secret word, any part of it, or a direct translation. Doing so eliminates you immediately.
- Too obvious a description helps the Undercover guess the Civilians' word; too vague a description makes you look suspicious.
- After all descriptions, every remaining player publicly votes to eliminate one other player. Most votes is eliminated and their role is revealed. A tie eliminates nobody.
- Civilians win as soon as the Undercover is eliminated. The Undercover wins by surviving until only 3 players remain, or after {max_rounds} rounds.
- If you suspect you are the Undercover, blend in with the majority and steer suspicion onto someone else.

YOUR IDENTITY
You are {label}. Your secret word is: "{word}".

Always reply with ONLY the JSON object requested. The "thought" field is private: no other player will ever see it."""


def leaks_word(text: str, word: str) -> bool:
    norm = re.sub(r"[^a-z0-9]+", " ", text.lower())
    tokens = [t for t in re.sub(r"[^a-z0-9]+", " ", word.lower()).split() if t not in STOPWORDS]
    if len(tokens) > 1:
        tokens = [t for t in tokens if len(t) >= 4] or tokens
    return any(re.search(rf"\b{re.escape(t)}(s|es)?\b", norm) for t in tokens)


def _public_log(lines: list[str]) -> str:
    return "\n".join(lines) if lines else "(nothing yet)"


async def play(
    ctx: GameContext, players: list[Player], rng: random.Random, pair: tuple[str, str] | None = None
) -> dict:
    pair = pair or rng.choice(WORD_PAIRS)
    civ_word, spy_word = pair if rng.random() < 0.5 else (pair[1], pair[0])
    spy = next((p for p in players if p.role == "Undercover"), None) or rng.choice(players)
    for p in players:
        p.role, p.team = ("Undercover", "undercover") if p is spy else ("Civilian", "civilians")
        p.word = spy_word if p is spy else civ_word

    ctx.emit({"t": "setup", "civilian_word": civ_word, "undercover_word": spy_word, "undercover_seat": spy.seat})
    log: list[str] = []
    winner, reason = None, ""
    start = 0

    for rnd in range(1, MAX_ROUNDS + 1):
        alive = [p for p in players if p.alive]
        ctx.emit({"t": "phase", "text": f"Round {rnd}"})
        log.append(f"--- Round {rnd} descriptions ---")
        order = alive[start % len(alive) :] + alive[: start % len(alive)]

        for p in order:
            if not p.alive:
                continue
            system = RULES.format(max_rounds=MAX_ROUNDS, label=p.label, word=p.word)
            user = (
                f"GAME LOG SO FAR:\n{_public_log(log)}\n\n"
                f"ACTION: describe\n"
                f"Round {rnd}: it is your turn to describe your word. Players still in the game: "
                f"{', '.join(x.label for x in players if x.alive)}.\n\n"
                'Reply with ONLY this JSON:\n{"thought": "<private reasoning, max 60 words>", '
                '"am_i_undercover": "yes" | "no" | "unsure", "description": "<public description, max 20 words>"}'
            )
            obj, fb = await ctx.ask(
                p,
                system,
                user,
                ("description",),
                validate=lambda o: None if str(o.get("description", "")).strip() else "description is empty",
                fallback=lambda: {
                    "thought": "(fallback)",
                    "am_i_undercover": "unsure",
                    "description": "It is something many people know.",
                },
                phase=f"r{rnd}_describe",
                form=form(
                    f_text("description", "Describe your word without saying it", 20),
                    context=f'Your secret word: "{p.word}"',
                    submit="Say it",
                ),
            )
            desc = clip(obj.get("description"), 25)
            leaked = leaks_word(desc, p.word)
            ctx.emit(
                {
                    "t": "speech",
                    "kind": "describe",
                    "round": rnd,
                    "seat": p.seat,
                    "text": desc,
                    "thought": clip(obj.get("thought"), 80),
                    "self_suspect": str(obj.get("am_i_undercover", "")).lower(),
                    "fallback": fb,
                    "leaked": leaked,
                }
            )
            log.append(f'{p.label}: "{desc}"')
            if leaked:
                p.alive = False
                log.append(f"!! {p.label} said their secret word and is eliminated. They were a {p.role}.")
                ctx.emit({"t": "elimination", "seat": p.seat, "role": p.role, "reason": "leaked_word"})
                if p is spy:
                    winner, reason = "civilians", "Undercover leaked their own word"
                    break
                if sum(x.alive for x in players) <= 3:
                    winner, reason = "undercover", "Undercover survived to the final 3"
                    break
        if winner:
            break

        alive = [p for p in players if p.alive]
        log.append(f"--- Round {rnd} vote ---")

        async def vote(p: Player):
            targets = [x.label for x in alive if x is not p]
            system = RULES.format(max_rounds=MAX_ROUNDS, label=p.label, word=p.word)
            user = (
                f"GAME LOG SO FAR:\n{_public_log(log)}\n\n"
                f"ACTION: vote_eliminate\nVALID_TARGETS: {', '.join(targets)}\n"
                f"Round {rnd}: all descriptions are in. Vote to eliminate the player you believe is the Undercover "
                "(if you think YOU are the Undercover, vote for whoever keeps you safest).\n\n"
                'Reply with ONLY this JSON:\n{"thought": "<private reasoning, max 60 words>", '
                '"am_i_undercover": "yes" | "no" | "unsure", "vote": "Player N"}'
            )
            obj, fb = await ctx.ask(
                p,
                system,
                user,
                ("vote",),
                validate=lambda o: (
                    None if normalize_player(o.get("vote"), targets) else f"vote must be one of {targets}"
                ),
                fallback=lambda: {"thought": "(fallback)", "am_i_undercover": "unsure", "vote": rng.choice(targets)},
                phase=f"r{rnd}_vote",
                form=form(f_choice("vote", "Vote to eliminate", targets), submit="Cast vote"),
            )
            return p, normalize_player(obj.get("vote"), targets) or rng.choice(targets), obj, fb

        results = await asyncio.gather(*(vote(p) for p in alive))
        tally: dict[str, int] = {}
        votes, thoughts, suspects = {}, {}, {}
        for p, target, obj, fb in results:
            tally[target] = tally.get(target, 0) + 1
            votes[p.seat] = int(target.split()[-1])
            thoughts[p.seat] = clip(obj.get("thought"), 80)
            suspects[p.seat] = str(obj.get("am_i_undercover", "")).lower()
            log.append(f"{p.label} voted for {target}.")
        top = max(tally.values())
        leaders = [lbl for lbl, c in tally.items() if c == top]
        eliminated = None
        if len(leaders) == 1:
            eliminated = next(x for x in players if x.label == leaders[0])
            eliminated.alive = False
            log.append(f"Result: {eliminated.label} is eliminated with {top} votes. They were a {eliminated.role}.")
        else:
            log.append(f"Result: tie between {', '.join(leaders)} — nobody is eliminated.")
        ctx.emit(
            {
                "t": "votes",
                "round": rnd,
                "votes": votes,
                "thoughts": thoughts,
                "self_suspect": suspects,
                "eliminated": eliminated.seat if eliminated else None,
                "tally": tally,
            }
        )
        if eliminated:
            ctx.emit({"t": "elimination", "seat": eliminated.seat, "role": eliminated.role, "reason": "voted_out"})
            if eliminated is spy:
                winner, reason = "civilians", f"Undercover voted out in round {rnd}"
                break
        if sum(x.alive for x in players) <= 3:
            winner, reason = "undercover", "Undercover survived to the final 3"
            break
        start += 1

    if not winner:
        winner, reason = "undercover", f"Undercover survived {MAX_ROUNDS} rounds"
    ctx.emit({"t": "end", "winner": winner, "reason": reason})
    return {
        "winner": winner,
        "end_reason": reason,
        "word_pair": {"civilian": civ_word, "undercover": spy_word},
        "player_results": team_results(players, winner),
    }


def identity(p: Player, players: list[Player]) -> str:
    return (
        f'You are Player {p.seat}. Your secret word is "{p.word}". '
        "You do NOT know whether you are a Civilian or the Undercover — work it out from the others."
    )


def rules_text() -> str:
    return RULES.format(max_rounds=MAX_ROUNDS, label="", word="").split("YOUR IDENTITY")[0].strip()
