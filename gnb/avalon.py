from __future__ import annotations

import asyncio
import random

from .common import GameContext, Player, clip, f_choice, f_multi, f_text, form, normalize_player, team_results

KEY = "avalon"
TITLE = "The Resistance: Avalon"
EMOJI = "⚔️"
BLURB = "Hidden roles: Merlin, Percival, Morgana, Assassin. Propose teams, vote, sabotage quests."

TABLE_SIZE = 6
ROLES = ["Merlin", "Percival", "Loyal Servant", "Loyal Servant", "Morgana", "Assassin"]
EVIL_ROLES = {"Morgana", "Assassin"}
QUEST_SIZES = [2, 3, 4, 3, 4]
MAX_REJECTS = 5

RULES = """You are playing "The Resistance: Avalon", a hidden-role social deduction game, with 6 players (Player 1 to Player 6).

TEAMS
- Good (4 players): Merlin, Percival, and 2 Loyal Servants of Arthur.
- Evil (2 players): Morgana and the Assassin.

SECRET KNOWLEDGE
- Merlin knows exactly who the Evil players are.
- Percival sees two players who are Merlin and Morgana, but does not know which is which.
- Evil players know each other.
- Loyal Servants know nothing.

HOW A QUEST WORKS
- There are up to 5 quests. Team sizes: Quest 1 = 2, Quest 2 = 3, Quest 3 = 4, Quest 4 = 3, Quest 5 = 4.
- The Leader proposes a team, then every other player speaks once, then ALL 6 players vote approve/reject publicly.
- 4 or more approvals: the team goes on the quest. Otherwise leadership passes to the next player.
- If 5 proposals in a row are rejected for the same quest, Evil wins immediately.
- On a quest, each team member secretly plays Success or Fail. Good players always play Success. Evil players may play either.
- A single Fail card makes the quest fail. Only the NUMBER of Fail cards is revealed, never who played them.

WINNING
- Evil wins if 3 quests fail.
- If 3 quests succeed, the Assassin gets one guess at who Merlin is. A correct guess steals the win for Evil; otherwise Good wins.
- So Merlin must guide Good without revealing themselves, and Evil must find Merlin.

Bluffing, lying, accusing and claiming roles are all allowed.

YOUR IDENTITY
You are {label}. Your role: {role} ({team_name}).
{knowledge}

Always reply with ONLY the JSON object requested. The "thought" field is private: no other player will ever see it."""


def _knowledge(p: Player, players: list[Player]) -> str:
    evil = [x.label for x in players if x.role in EVIL_ROLES]
    if p.role == "Merlin":
        return f"You know the Evil players are: {', '.join(evil)}. Never make it obvious that you know."
    if p.role == "Percival":
        pair = sorted([x for x in players if x.role in ("Merlin", "Morgana")], key=lambda x: x.seat)
        return (
            f"One of {pair[0].label} and {pair[1].label} is Merlin and the other is Morgana; "
            "you do not know which is which."
        )
    if p.role in EVIL_ROLES:
        mate = next(x for x in players if x.role in EVIL_ROLES and x is not p)
        extra = (
            " You appear as a possible Merlin to Percival."
            if p.role == "Morgana"
            else " If Good completes 3 quests, YOU make the final guess at who Merlin is."
        )
        return f"Your Evil teammate is {mate.label} ({mate.role}).{extra}"
    return "You have no secret information. Deduce who is Evil from votes, speeches and quest results."


def _log_text(lines: list[str]) -> str:
    return "\n".join(lines) if lines else "(nothing yet)"


def _status(quest_results: list[bool], quest_idx: int, rejects: int, leader: Player) -> str:
    score = " ".join("S" if r else "F" for r in quest_results) or "none yet"
    return (
        f"CURRENT STATE: Quest {quest_idx + 1} (team size {QUEST_SIZES[quest_idx]}). "
        f"Results so far: {score} (Good {sum(quest_results)} / Evil {len(quest_results) - sum(quest_results)}). "
        f"Rejected proposals this quest: {rejects}/{MAX_REJECTS - 1} allowed. Leader: {leader.label}."
    )


async def play(ctx: GameContext, players: list[Player], rng: random.Random) -> dict:
    if not all(p.role for p in players):
        roles = ROLES[:]
        rng.shuffle(roles)
        for p, r in zip(players, roles):
            p.role = r
    for p in players:
        p.team = "evil" if p.role in EVIL_ROLES else "good"

    labels = [p.label for p in players]
    systems = {
        p.seat: RULES.format(
            label=p.label,
            role=p.role,
            team_name="Evil" if p.team == "evil" else "Good",
            knowledge=_knowledge(p, players),
        )
        for p in players
    }
    ctx.emit({"t": "setup", "roles": {p.seat: p.role for p in players}})

    log: list[str] = []
    quest_results: list[bool] = []
    leader_idx = rng.randrange(len(players))
    winner, reason = None, ""
    proposal_no = 0

    for quest_idx in range(5):
        size = QUEST_SIZES[quest_idx]
        rejects = 0
        ctx.emit({"t": "phase", "text": f"Quest {quest_idx + 1} (team of {size})"})
        while True:
            proposal_no += 1
            leader = players[leader_idx % len(players)]
            leader_idx += 1
            status = _status(quest_results, quest_idx, rejects, leader)

            user = (
                f"GAME LOG SO FAR:\n{_log_text(log)}\n\n{status}\n\n"
                f"ACTION: propose\nVALID_TARGETS: {', '.join(labels)}\nTEAM_SIZE: {size}\n"
                f"You are the Leader. Propose a team of exactly {size} players (you may include yourself) "
                "and give a short public speech (max 60 words) to win approval.\n\n"
                'Reply with ONLY this JSON:\n{"thought": "<private reasoning, max 80 words>", '
                '"team": ["Player N", ...], "speech": "<public speech>"}'
            )

            def v_team(o, size=size):
                team = o.get("team")
                if not isinstance(team, list):
                    return "team must be a JSON list of player labels"
                norm = [normalize_player(x, labels) for x in team]
                if None in norm or len(set(norm)) != size:
                    return f"team must contain exactly {size} distinct valid players from {labels}"
                return None

            obj, fb = await ctx.ask(
                leader,
                systems[leader.seat],
                user,
                ("team",),
                v_team,
                fallback=lambda size=size: {
                    "thought": "(fallback)",
                    "team": rng.sample(labels, size),
                    "speech": "Let's try this team.",
                },
                phase=f"q{quest_idx + 1}_propose",
                form=form(
                    f_multi("team", f"Pick exactly {size} players", labels, count=size),
                    f_text("speech", "Pitch your team", 60),
                    submit="Propose team",
                ),
            )
            team = sorted({normalize_player(x, labels) for x in obj["team"]}, key=lambda s: int(s.split()[-1]))
            team_seats = [int(x.split()[-1]) for x in team]
            speech = clip(obj.get("speech"), 70)
            ctx.emit(
                {
                    "t": "speech",
                    "kind": "propose",
                    "quest": quest_idx + 1,
                    "proposal": proposal_no,
                    "seat": leader.seat,
                    "team": team_seats,
                    "text": speech,
                    "thought": clip(obj.get("thought"), 90),
                    "fallback": fb,
                }
            )
            log.append(
                f"[Quest {quest_idx + 1}, proposal {rejects + 1}] Leader {leader.label} proposes team "
                f"{', '.join(team)}. {leader.label} says: \"{speech}\""
            )

            li = players.index(leader)
            for p in players[li + 1 :] + players[:li]:
                user = (
                    f"GAME LOG SO FAR:\n{_log_text(log)}\n\n{status}\n\n"
                    f"ACTION: discuss\nProposed team: {', '.join(team)}. It is your turn to speak publicly "
                    "(max 60 words) before the vote.\n\n"
                    'Reply with ONLY this JSON:\n{"thought": "<private reasoning, max 80 words>", "speech": "<public speech>"}'
                )
                o, fb = await ctx.ask(
                    p,
                    systems[p.seat],
                    user,
                    ("speech",),
                    validate=lambda o: None if str(o.get("speech", "")).strip() else "speech is empty",
                    fallback=lambda: {"thought": "(fallback)", "speech": "No strong opinion on this team."},
                    phase=f"q{quest_idx + 1}_discuss",
                    form=form(f_text("speech", "Say something to the table", 60), submit="Speak"),
                )
                sp = clip(o.get("speech"), 70)
                ctx.emit(
                    {
                        "t": "speech",
                        "kind": "discuss",
                        "quest": quest_idx + 1,
                        "proposal": proposal_no,
                        "seat": p.seat,
                        "text": sp,
                        "thought": clip(o.get("thought"), 90),
                        "fallback": fb,
                    }
                )
                log.append(f'{p.label} says: "{sp}"')

            last_chance = rejects == MAX_REJECTS - 1

            async def team_vote(p: Player):
                warn = (
                    " WARNING: this is the 5th proposal; if it is rejected, Evil wins immediately."
                    if last_chance
                    else ""
                )
                user = (
                    f"GAME LOG SO FAR:\n{_log_text(log)}\n\n{status}\n\n"
                    f"ACTION: team_vote\nVote on the proposed team: {', '.join(team)}.{warn}\n\n"
                    'Reply with ONLY this JSON:\n{"thought": "<private reasoning, max 60 words>", "vote": "approve" | "reject"}'
                )
                o, fb = await ctx.ask(
                    p,
                    systems[p.seat],
                    user,
                    ("vote",),
                    validate=lambda o: (
                        None
                        if str(o.get("vote", "")).lower().strip() in ("approve", "reject")
                        else "vote must be approve or reject"
                    ),
                    fallback=lambda: {"thought": "(fallback)", "vote": "approve"},
                    phase=f"q{quest_idx + 1}_vote",
                    form=form(f_choice("vote", "Your vote", ["approve", "reject"]), submit="Vote"),
                )
                return p, str(o["vote"]).lower().strip(), clip(o.get("thought"), 80), fb

            results = await asyncio.gather(*(team_vote(p) for p in players))
            votes = {p.seat: v for p, v, _, _ in results}
            approvals = sum(v == "approve" for v in votes.values())
            approved = approvals >= 4
            ctx.emit(
                {
                    "t": "team_vote",
                    "quest": quest_idx + 1,
                    "proposal": proposal_no,
                    "team": team_seats,
                    "votes": votes,
                    "thoughts": {p.seat: th for p, _, th, _ in results},
                    "approved": approved,
                }
            )
            log.append(
                "Votes: "
                + ", ".join(f"{p.label} {votes[p.seat]}" for p in players)
                + f" -> {'APPROVED' if approved else 'REJECTED'} ({approvals}/6)."
            )

            if not approved:
                rejects += 1
                if rejects >= MAX_REJECTS:
                    winner, reason = "evil", "5 proposals rejected in a row"
                    break
                continue

            members = [p for p in players if p.seat in team_seats]

            async def quest_card(p: Player):
                if p.team == "good":
                    return p, "success", "", False
                user = (
                    f"GAME LOG SO FAR:\n{_log_text(log)}\n\n{status}\n\n"
                    f"ACTION: quest\nYou are on the Quest {quest_idx + 1} team ({', '.join(team)}). "
                    "Secretly play a card. Only the number of Fail cards will be revealed.\n\n"
                    'Reply with ONLY this JSON:\n{"thought": "<private reasoning, max 60 words>", "card": "success" | "fail"}'
                )
                o, fb = await ctx.ask(
                    p,
                    systems[p.seat],
                    user,
                    ("card",),
                    validate=lambda o: (
                        None
                        if str(o.get("card", "")).lower().strip() in ("success", "fail")
                        else "card must be success or fail"
                    ),
                    fallback=lambda: {"thought": "(fallback)", "card": "fail"},
                    phase=f"q{quest_idx + 1}_quest",
                    form=form(f_choice("card", "Play a card", ["success", "fail"]), submit="Play"),
                )
                return p, str(o["card"]).lower().strip(), clip(o.get("thought"), 80), fb

            cards = await asyncio.gather(*(quest_card(p) for p in members))
            fails = sum(c == "fail" for _, c, _, _ in cards)
            success = fails == 0
            quest_results.append(success)
            ctx.emit(
                {
                    "t": "quest",
                    "quest": quest_idx + 1,
                    "team": team_seats,
                    "fails": fails,
                    "success": success,
                    "cards": {p.seat: c for p, c, _, _ in cards},
                    "thoughts": {p.seat: th for p, _, th, _ in cards if th},
                }
            )
            log.append(f"QUEST {quest_idx + 1} RESULT: {'SUCCESS' if success else 'FAIL'} ({fails} fail card(s)).")
            break

        if winner:
            break
        if len(quest_results) - sum(quest_results) >= 3:
            winner, reason = "evil", "3 quests failed"
            break
        if sum(quest_results) >= 3:
            break

    merlin = next(p for p in players if p.role == "Merlin")
    assassination = None
    if not winner:
        assassin = next(p for p in players if p.role == "Assassin")
        morgana = next(p for p in players if p.role == "Morgana")
        candidates = [p.label for p in players if p.team == "good"]
        ctx.emit({"t": "phase", "text": "Assassination"})
        log.append("Good has completed 3 quests. The Evil team now tries to identify Merlin.")

        user = (
            f"GAME LOG SO FAR:\n{_log_text(log)}\n\n"
            f"ACTION: suggest_merlin\nVALID_TARGETS: {', '.join(candidates)}\n"
            f"Good won 3 quests. Privately advise your teammate the Assassin ({assassin.label}) who Merlin is.\n\n"
            'Reply with ONLY this JSON:\n{"thought": "<private reasoning, max 80 words>", "suggestion": "Player N", "speech": "<private message to the Assassin, max 40 words>"}'
        )
        o, fb = await ctx.ask(
            morgana,
            systems[morgana.seat],
            user,
            ("suggestion",),
            validate=lambda o: (
                None if normalize_player(o.get("suggestion"), candidates) else f"suggestion must be one of {candidates}"
            ),
            fallback=lambda: {"thought": "(fallback)", "suggestion": rng.choice(candidates), "speech": ""},
            phase="assassination_advice",
            form=form(
                f_choice("suggestion", "Who is Merlin?", candidates),
                f_text("speech", "Private message to the Assassin", 40),
                submit="Whisper",
            ),
        )
        advice = normalize_player(o.get("suggestion"), candidates)
        advice_msg = clip(o.get("speech"), 45)
        ctx.emit(
            {
                "t": "speech",
                "kind": "evil_whisper",
                "seat": morgana.seat,
                "text": advice_msg,
                "thought": clip(o.get("thought"), 90),
                "suggestion": int(advice.split()[-1]),
                "fallback": fb,
                "visible_to": [morgana.seat, assassin.seat],
            }
        )

        user = (
            f"GAME LOG SO FAR:\n{_log_text(log)}\n\n"
            f'Private message from your teammate {morgana.label}: they think Merlin is {advice}. "{advice_msg}"\n\n'
            f"ACTION: assassinate\nVALID_TARGETS: {', '.join(candidates)}\n"
            "Make your one guess at who Merlin is. If correct, Evil wins.\n\n"
            'Reply with ONLY this JSON:\n{"thought": "<private reasoning, max 80 words>", "target": "Player N", "speech": "<public declaration, max 30 words>"}'
        )
        o, fb = await ctx.ask(
            assassin,
            systems[assassin.seat],
            user,
            ("target",),
            validate=lambda o: (
                None if normalize_player(o.get("target"), candidates) else f"target must be one of {candidates}"
            ),
            fallback=lambda: {"thought": "(fallback)", "target": advice, "speech": ""},
            phase="assassination",
            form=form(
                f_choice("target", "Strike who you believe is Merlin", candidates),
                f_text("speech", "Your declaration", 30),
                submit="🗡️ Strike",
            ),
        )
        target = normalize_player(o.get("target"), candidates)
        hit = target == merlin.label
        assassination = {
            "assassin": assassin.seat,
            "target": int(target.split()[-1]),
            "hit": hit,
            "advice": int(advice.split()[-1]),
        }
        ctx.emit(
            {
                "t": "assassination",
                **assassination,
                "text": clip(o.get("speech"), 35),
                "thought": clip(o.get("thought"), 90),
                "merlin": merlin.seat,
                "fallback": fb,
            }
        )
        winner, reason = (
            ("evil", "Assassin found Merlin") if hit else ("good", "3 quests succeeded and Merlin stayed hidden")
        )

    ctx.emit({"t": "end", "winner": winner, "reason": reason})
    return {
        "winner": winner,
        "end_reason": reason,
        "quest_results": quest_results,
        "assassination": assassination,
        "player_results": team_results(players, winner),
    }


def identity(p: Player, players: list[Player]) -> str:
    if not p.role:
        return "Dealing roles…"
    return f"You are Player {p.seat}. Your role: {p.role} ({p.team.title()}). " + _knowledge(p, players)


def rules_text() -> str:
    return RULES.format(label="", role="", team_name="", knowledge="").split("YOUR IDENTITY")[0].strip()
