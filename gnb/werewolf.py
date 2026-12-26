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

KEY = "werewolf"
TITLE = "Werewolf"
EMOJI = "🐺"
BLURB = "2 Werewolves hunt at night; the Seer inspects, the Doctor protects. By day, talk and vote someone out."
ROLES = ["Werewolf", "Werewolf", "Seer", "Doctor", "Villager", "Villager"]
MAX_DAYS = 5

RULES = """You are playing WEREWOLF, a social deduction game, with 6 players (Player 1 to Player 6).

ROLES
- 2 Werewolves (Wolf team): they know each other. Each night they choose one player to kill.
- Seer (Village team): each night, inspects one player and learns whether they are a Werewolf.
- Doctor (Village team): each night, protects one player from being killed (cannot protect the same player two nights in a row).
- 2 Villagers (Village team): no special power.

FLOW
- The game starts at Night 1. At dawn the night's victim (if not protected) is announced and their role is revealed.
- During the Day every living player speaks once, then all living players vote publicly to eliminate one player.
  The player with the most votes is eliminated and their role is revealed. A tie eliminates nobody.
- The Village wins when both Werewolves are eliminated.
- The Werewolves win when the number of living Werewolves equals or exceeds the number of living Village players.

Lying, bluffing and fake role-claims are allowed (e.g. a Werewolf may claim to be the Seer).

YOUR IDENTITY
You are {label}. Your role: {role}.
{knowledge}

Always reply with ONLY the JSON object requested. The "thought" field is private: no other player will ever see it."""


def _knowledge(p: Player, players: list[Player]) -> str:
    if p.role == "Werewolf":
        mate = next(x for x in players if x.role == "Werewolf" and x is not p)
        return f"Your fellow Werewolf is {mate.label}."
    if p.role == "Seer":
        return "Each night you will inspect one player."
    if p.role == "Doctor":
        return "Each night you will protect one player (yourself allowed)."
    return "You have no special power. Find the Werewolves through discussion and votes."


def identity(p: Player, players: list[Player]) -> str:
    if not p.role:
        return "Dealing roles…"
    return (
        f"You are Player {p.seat}. Your role: {p.role} ({'Wolf' if p.team == 'wolves' else 'Village'} team). "
        + _knowledge(p, players)
    )


def rules_text() -> str:
    return RULES.split("YOUR IDENTITY")[0].strip()


async def play(ctx: GameContext, players: list[Player], rng: random.Random) -> dict:
    assign_roles(players, ROLES, rng)
    for p in players:
        p.team = "wolves" if p.role == "Werewolf" else "village"
    ctx.emit({"t": "setup", "roles": {p.seat: p.role for p in players}})
    systems = {p.seat: RULES.format(label=p.label, role=p.role, knowledge=_knowledge(p, players)) for p in players}
    log: list[str] = []
    seer_notes: list[str] = []
    last_protected: str | None = None
    winner, reason = None, ""
    stats = {"seer_checks": [], "doctor_saves": 0}

    def alive():
        return [p for p in players if p.alive]

    def check_win():
        wolves = sum(p.alive and p.team == "wolves" for p in players)
        village = sum(p.alive and p.team == "village" for p in players)
        if wolves == 0:
            return "village", "Both Werewolves were eliminated"
        if wolves >= village:
            return "wolves", "Werewolves reached parity with the Village"
        return None, ""

    def private_state(p: Player) -> str:
        s = "STATE: Alive players: " + ", ".join(x.label for x in alive()) + "."
        if p.role == "Werewolf":
            mate = next(x for x in players if x.role == "Werewolf" and x is not p)
            s += f" Your fellow Werewolf {mate.label} is {'alive' if mate.alive else 'dead'}."
        if p.role == "Seer" and seer_notes:
            s += " Your inspections so far: " + "; ".join(seer_notes) + "."
        if p.role == "Doctor" and last_protected:
            s += f" You protected {last_protected} last night (cannot repeat)."
        return s

    for day in range(1, MAX_DAYS + 1):
        ctx.phase(f"Night {day}")
        log.append(f"--- Night {day} ---")
        wolves = [p for p in alive() if p.role == "Werewolf"]
        prey = [x.label for x in alive() if x.role != "Werewolf"]
        kill_target = None
        partner_msg = ""
        for i, w in enumerate(wolves):
            note = f'\nYour partner says: "{partner_msg}"' if partner_msg else ""
            user = build_prompt(
                log,
                "wolf_kill",
                f"Night {day}. Choose a player to kill and send a short private message to your partner.{note}",
                {"target": '"Player N"', "message": '"<private message to your partner, max 30 words>"'},
                state=private_state(w),
                markers={"VALID_TARGETS": ", ".join(prey)},
            )
            o, fb = await ctx.ask(
                w,
                systems[w.seat],
                user,
                ("target",),
                validate=lambda o: None if normalize_player(o.get("target"), prey) else f"target must be one of {prey}",
                fallback=lambda: {"thought": "(fallback)", "target": rng.choice(prey), "message": ""},
                phase=f"n{day}_wolf",
                form=form(
                    f_choice("target", "Who do the wolves kill?", prey),
                    f_text("message", "Private message to your partner", 30, optional=True),
                    context=f"{private_state(w)}{note}",
                    submit="Hunt",
                ),
            )
            kill_target = normalize_player(o["target"], prey)
            partner_msg = clip(o.get("message"), 35)
            ctx.act(
                w.seat,
                "Wolf kill vote",
                f"targets {kill_target}",
                say=partner_msg,
                thought=clip(o.get("thought"), 80),
                visible_to=[x.seat for x in players if x.role == "Werewolf"],
            )

        seer = next((p for p in alive() if p.role == "Seer"), None)
        if seer:
            opts = [x.label for x in alive() if x is not seer]
            user = build_prompt(
                log,
                "seer_check",
                f"Night {day}. Choose one player to inspect.",
                {"target": '"Player N"'},
                state=private_state(seer),
                markers={"VALID_TARGETS": ", ".join(opts)},
            )
            o, fb = await ctx.ask(
                seer,
                systems[seer.seat],
                user,
                ("target",),
                validate=lambda o: None if normalize_player(o.get("target"), opts) else f"target must be one of {opts}",
                fallback=lambda: {"thought": "(fallback)", "target": rng.choice(opts)},
                phase=f"n{day}_seer",
                form=form(f_choice("target", "Inspect a player", opts), context=private_state(seer), submit="Inspect"),
            )
            t = next(x for x in players if x.label == normalize_player(o["target"], opts))
            verdict = "a WEREWOLF" if t.role == "Werewolf" else "NOT a Werewolf"
            seer_notes.append(f"{t.label} is {verdict}")
            stats["seer_checks"].append({"seer": seer.seat, "target": t.seat, "wolf": t.role == "Werewolf"})
            ctx.act(
                seer.seat,
                "Seer inspects",
                f"{t.label} → {verdict}",
                thought=clip(o.get("thought"), 80),
                visible_to=[seer.seat],
            )

        doctor = next((p for p in alive() if p.role == "Doctor"), None)
        protected = None
        if doctor:
            opts = [x.label for x in alive() if x.label != last_protected]
            user = build_prompt(
                log,
                "doctor_protect",
                f"Night {day}. Choose one player to protect tonight.",
                {"target": '"Player N"'},
                state=private_state(doctor),
                markers={"VALID_TARGETS": ", ".join(opts)},
            )
            o, fb = await ctx.ask(
                doctor,
                systems[doctor.seat],
                user,
                ("target",),
                validate=lambda o: None if normalize_player(o.get("target"), opts) else f"target must be one of {opts}",
                fallback=lambda: {"thought": "(fallback)", "target": rng.choice(opts)},
                phase=f"n{day}_doctor",
                form=form(
                    f_choice("target", "Protect a player", opts), context=private_state(doctor), submit="Protect"
                ),
            )
            protected = normalize_player(o["target"], opts)
            last_protected = protected
            ctx.act(
                doctor.seat, "Doctor protects", protected, thought=clip(o.get("thought"), 80), visible_to=[doctor.seat]
            )

        if kill_target and kill_target != protected:
            victim = next(x for x in players if x.label == kill_target)
            victim.alive = False
            log.append(f"Dawn: {victim.label} was killed during the night. They were a {victim.role}.")
            ctx.announce(f"🌅 Dawn: Player {victim.seat} was killed in the night. They were a {victim.role}.", "bad")
            ctx.emit({"t": "elimination", "seat": victim.seat, "role": victim.role, "reason": "killed"})
        else:
            if kill_target:
                stats["doctor_saves"] += 1
            log.append("Dawn: nobody died last night.")
            ctx.announce("🌅 Dawn: nobody died last night.", "good")
        winner, reason = check_win()
        if winner:
            break

        ctx.phase(f"Day {day}")
        log.append(f"--- Day {day} discussion ---")
        order = alive()
        k = (day - 1) % len(order)
        for p in order[k:] + order[:k]:
            user = build_prompt(
                log,
                "discuss",
                f"Day {day}. It is your turn to speak to the village (max 60 words).",
                {"speech": '"<public speech>"'},
                state=private_state(p),
            )
            o, fb = await ctx.ask(
                p,
                systems[p.seat],
                user,
                ("speech",),
                validate=lambda o: None if str(o.get("speech", "")).strip() else "speech is empty",
                fallback=lambda: {"thought": "(fallback)", "speech": "I'm still thinking about who to trust."},
                phase=f"d{day}_speech",
                form=form(f_text("speech", "Speak to the village", 60), context=private_state(p), submit="Speak"),
            )
            sp = clip(o.get("speech"), 70)
            ctx.say(p.seat, "Day speech", sp, thought=clip(o.get("thought"), 90))
            log.append(f'{p.label} says: "{sp}"')

        voters = alive()

        async def vote(p: Player):
            opts = [x.label for x in voters if x is not p]
            user = build_prompt(
                log,
                "vote_eliminate",
                f"Day {day}. Vote to eliminate one player.",
                {"vote": '"Player N"'},
                state=private_state(p),
                markers={"VALID_TARGETS": ", ".join(opts)},
            )
            o, fb = await ctx.ask(
                p,
                systems[p.seat],
                user,
                ("vote",),
                validate=lambda o: None if normalize_player(o.get("vote"), opts) else f"vote must be one of {opts}",
                fallback=lambda: {"thought": "(fallback)", "vote": rng.choice(opts)},
                phase=f"d{day}_vote",
                form=form(f_choice("vote", "Vote to eliminate", opts), context=private_state(p), submit="Vote"),
            )
            return p, normalize_player(o["vote"], opts), clip(o.get("thought"), 80)

        res = await asyncio.gather(*(vote(p) for p in voters))
        tally: dict[str, int] = {}
        for _, t, _ in res:
            tally[t] = tally.get(t, 0) + 1
        top = max(tally.values())
        leaders = [l for l, c in tally.items() if c == top]
        out = next(x for x in players if x.label == leaders[0]) if len(leaders) == 1 else None
        result = f"Player {out.seat} eliminated ({out.role})" if out else "tie — nobody eliminated"
        ctx.votes(f"Day {day} vote", {p.seat: seat_of(t) for p, t, _ in res}, {p.seat: th for p, _, th in res}, result)
        log.append("Votes: " + ", ".join(f"{p.label}->{t}" for p, t, _ in res) + f". Result: {result}.")
        if out:
            out.alive = False
            ctx.emit({"t": "elimination", "seat": out.seat, "role": out.role, "reason": "voted_out"})
        winner, reason = check_win()
        if winner:
            break

    if not winner:
        winner, reason = "wolves", f"Werewolves survived {MAX_DAYS} days"
    ctx.emit({"t": "end", "winner": winner, "reason": reason})
    return {"winner": winner, "end_reason": reason, "player_results": team_results(players, winner), "extra": stats}


def extra_stats(records: list[dict]) -> dict:
    from collections import defaultdict

    S = defaultdict(lambda: defaultdict(int))
    for rec in records:
        seats = {p["seat"]: p for p in rec["players"]}
        wolves = {s for s, p in seats.items() if p["role"] == "Werewolf"}
        for s, p in seats.items():
            S[p["model_name"]][f"{p['team']}_games"] += 1
            S[p["model_name"]][f"{p['team']}_wins"] += rec["winner"] == p["team"]
        for c in rec.get("extra", {}).get("seer_checks", []):
            S[seats[c["seer"]]["model_name"]]["seer_checks"] += 1
            S[seats[c["seer"]]["model_name"]]["seer_hits"] += c["wolf"]
        for ev in rec["events"]:
            if ev["t"] == "votes":
                for v, t in ev["votes"].items():
                    p = seats[int(v)]
                    if p["team"] == "village":
                        S[p["model_name"]]["village_votes"] += 1
                        S[p["model_name"]]["village_votes_on_wolf"] += int(t) in wolves
    r = lambda a, b: round(a / b, 3) if b else None
    return {
        m: {
            "village_win_rate": r(s["village_wins"], s["village_games"]),
            "wolf_win_rate": r(s["wolves_wins"], s["wolves_games"]),
            "wolf_games": s["wolves_games"],
            "village_vote_accuracy": r(s["village_votes_on_wolf"], s["village_votes"]),
            "seer_hit_rate": r(s["seer_hits"], s["seer_checks"]),
        }
        for m, s in S.items()
    }
