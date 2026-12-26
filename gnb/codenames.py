from __future__ import annotations

import random
import re

from .common import (
    GameContext,
    Player,
    assign_roles,
    build_prompt,
    clip,
    f_multi,
    f_number,
    f_text,
    form,
    team_results,
    to_int,
)

KEY = "codenames"
TITLE = "Codenames"
EMOJI = "🟥"
BLURB = "Red vs Blue. Spymasters give one-word clues; operatives must find their agents and avoid the assassin."
ROLES = ["Red Spymaster", "Red Operative", "Red Operative", "Blue Spymaster", "Blue Operative", "Blue Operative"]
MAX_TURNS = 16

WORDS = """apple bank bark bat battery beach bear bell berlin board bolt bomb bond boot bottle bow box bridge brush buck
bug button calf canada capital car card carrot cast castle cat cell center chair change charge check chest china
chocolate church circle cliff cloak club code cold comic compound concert conductor contract cook copper cotton court
cover crane crash cricket cross crown cycle dance date day death deck degree diamond dice dinosaur doctor dog draft
dragon dress drill drop duck dwarf eagle egypt embassy engine england europe eye face fair fall fan fence field fighter
figure file film fire fish flute fly foot force forest fork france game gas genius germany ghost giant glass glove gold
grace grass greece green ground ham hand hawk head heart helicopter hole hollywood honey hood hook horn horse hospital
hotel ice iron jack jam jet jupiter kangaroo ketchup key kid king kiwi knife knight lab lap laser lawyer lead lemon
leprechaun life light limousine line link lion litter lock log london luck mail mammoth maple marble march mass match
mercury mexico microscope mine mint missile model mole moon moscow mount mouse mouth mug nail needle net night ninja
note novel nurse nut octopus oil olive olympus opera orange organ palm pan pants paper parachute park part pass paste
penguin phoenix piano pie pilot pin pipe pirate pistol pit pitch plane plastic plate platypus play plot point poison
pole police pool port post pound press princess pumpkin pupil pyramid queen rabbit racket ray revolution ring robin
robot rock rome root rose roulette round row ruler satellite saturn scale school scientist scorpion screen scuba seal
server shadow shakespeare shark ship shoe shop shot sink skyscraper slip slug smuggler snow snowman sock soldier soul
sound space spell spider spike spine spot spring spy square stadium staff star state stick stock straw stream strike
string sub suit superhero swing switch table tablet tag tail tap teacher telescope temple theater thief thumb tick tie
time tokyo tooth torch tower track train triangle trip trunk tube turkey undertaker unicorn vacuum van vet wake wall
war washer washington watch water wave web well whale whip wind witch worm yard""".split()

RULES = """You are playing CODENAMES with 6 players in two teams: Team Red (1 Spymaster + 2 Operatives) vs Team Blue (1 Spymaster + 2 Operatives).

RULES
- 25 words are on the board. Secretly: 9 are RED agents, 8 are BLUE agents, 7 are neutral bystanders, 1 is the ASSASSIN.
  Only the two Spymasters know which is which. Red goes first.
- On a team's turn, its Spymaster gives a clue: ONE single word (not a word on the board, not a form of one) plus a number
  = how many board words relate to it.
- The team's two Operatives discuss, then the team captain submits an ordered list of guesses (1 up to number+1 words).
  Guesses are revealed in order: a correct own-team word lets the team continue; a neutral or enemy word ends the turn;
  the ASSASSIN makes the team lose instantly.
- The first team to reveal all of its agents wins.

YOUR IDENTITY
You are {label}: {role}.

Always reply with ONLY the JSON object requested. The "thought" field is private: no other player will ever see it."""


def identity(p: Player, players: list[Player]) -> str:
    if not p.role:
        return "Dealing roles…"
    mates = ", ".join(x.label for x in players if x.team == p.team and x is not p)
    extra = " You see the secret key on the board panel." if "Spymaster" in p.role else ""
    return f"You are Player {p.seat}: {p.role}. Teammates: {mates}.{extra}"


def rules_text() -> str:
    return RULES.split("YOUR IDENTITY")[0].strip()


def _norm(w: str) -> str:
    return re.sub(r"[^a-z]", "", w.lower())


async def play(ctx: GameContext, players: list[Player], rng: random.Random) -> dict:
    assign_roles(players, ROLES, rng)
    for p in players:
        p.team = "red" if p.role.startswith("Red") else "blue"
    words = rng.sample(WORDS, 25)
    kinds = ["red"] * 9 + ["blue"] * 8 + ["neutral"] * 7 + ["assassin"]
    rng.shuffle(kinds)
    key = dict(zip(words, kinds))
    revealed: dict[str, str] = {}
    systems = {p.seat: RULES.format(label=p.label, role=p.role) for p in players}
    log: list[str] = []
    stats = {"clues": [], "guesses": []}
    ctx.emit({"t": "setup", "key": key})
    MARK = {"red": "🟥", "blue": "🟦", "neutral": "⬜", "assassin": "💀"}

    def public_board() -> str:
        rows = []
        for i in range(0, 25, 5):
            rows.append(
                "  ".join((f"[{MARK[revealed[w]]}{w}]" if w in revealed else w.upper()) for w in words[i : i + 5])
            )
        return "\n".join(rows)

    def key_board() -> str:
        rows = []
        for i in range(0, 25, 5):
            rows.append("  ".join(f"{MARK[key[w]]}{w}{'✓' if w in revealed else ''}" for w in words[i : i + 5]))
        return "\n".join(rows)

    def remaining(team: str) -> int:
        return sum(1 for w, k in key.items() if k == team and w not in revealed)

    def unrevealed() -> list[str]:
        return [w for w in words if w not in revealed]

    winner, reason = None, ""
    team = "red"
    captain_flip = {"red": 0, "blue": 0}
    for turn in range(1, MAX_TURNS + 1):
        spy = next(p for p in players if p.team == team and "Spymaster" in p.role)
        ops = [p for p in players if p.team == team and "Operative" in p.role]
        ctx.phase(f"Turn {turn} · {team.upper()} (Red {remaining('red')} left, Blue {remaining('blue')} left)")
        spymasters = [p.seat for p in players if "Spymaster" in p.role]
        ctx.board(
            f"Board · turn {turn}", public_board(), private={s: "SECRET KEY:\n" + key_board() for s in spymasters}
        )

        own_left = [w for w in unrevealed() if key[w] == team]
        st = (
            f"STATE: You are the {team.upper()} Spymaster. SECRET KEY (unrevealed): "
            + "; ".join(
                f"{k.upper()}: " + ", ".join(w for w in unrevealed() if key[w] == k)
                for k in ("red", "blue", "neutral", "assassin")
            )
            + f". Your team still needs: {', '.join(own_left)}."
        )
        board_set = {_norm(w) for w in words}

        def v_clue(o):
            c = _norm(str(o.get("clue", "")))
            n = to_int(o.get("number"))
            if not c or " " in str(o.get("clue", "")).strip():
                return "clue must be a single word"
            if any(c == b or (len(b) >= 3 and (b in c or c in b)) for b in board_set):
                return "clue cannot be (or contain / be contained in) a board word"
            if n is None or not (1 <= n <= 9):
                return "number must be 1-9"
            return None

        user = build_prompt(
            log,
            "give_clue",
            "Give a one-word clue and a number for your Operatives.",
            {"clue": '"<one word>"', "number": "<1-9>"},
            state=st + "\nBOARD:\n" + public_board(),
        )
        o, fb = await ctx.ask(
            spy,
            systems[spy.seat],
            user,
            ("clue", "number"),
            v_clue,
            fallback=lambda: {"thought": "(fallback)", "clue": "thing", "number": 1},
            phase=f"t{turn}_clue",
            form=form(
                f_text("clue", "One-word clue", 1), f_number("number", "Number", 1, 9), context=st, submit="Give clue"
            ),
        )
        clue, number = str(o["clue"]).strip().lower(), to_int(o["number"])
        ctx.say(spy.seat, "Clue", f"{clue.upper()} · {number}", thought=clip(o.get("thought"), 80))
        log.append(f"[Turn {turn}] {team.upper()} Spymaster {spy.label} clue: {clue.upper()} {number}")

        op_state = f"STATE: You are a {team.upper()} Operative. Clue: {clue.upper()} {number}."
        for op in ops:
            user = build_prompt(
                log,
                "discuss",
                "Discuss with your teammate which words fit the clue (max 40 words).",
                {"speech": '"<public speech>"'},
                state=op_state + "\nBOARD:\n" + public_board(),
            )
            o, fb = await ctx.ask(
                op,
                systems[op.seat],
                user,
                ("speech",),
                validate=lambda o: None if str(o.get("speech", "")).strip() else "speech is empty",
                fallback=lambda: {"thought": "(fallback)", "speech": "Not sure, let's be careful."},
                phase=f"t{turn}_discuss",
                form=form(f_text("speech", "Talk to your teammate", 40), context=op_state, submit="Speak"),
            )
            sp = clip(o["speech"], 45)
            ctx.say(op.seat, "Discussion", sp, thought=clip(o.get("thought"), 80))
            log.append(f'{op.label} ({team.upper()}): "{sp}"')

        captain = ops[captain_flip[team] % len(ops)]
        captain_flip[team] += 1
        opts = unrevealed()

        def v_guess(o, opts=opts, number=number):
            g = o.get("guesses")
            if not isinstance(g, list) or not g:
                return "guesses must be a non-empty JSON list of board words"
            norm = [_norm(str(x)) for x in g]
            valid = {_norm(w): w for w in opts}
            if any(x not in valid for x in norm) or len(set(norm)) != len(norm):
                return f"guesses must be distinct unrevealed board words: {opts}"
            if len(norm) > number + 1:
                return f"at most {number + 1} guesses"
            return None

        user = build_prompt(
            log,
            "guess",
            f"You are the captain this turn. Submit 1 to {number + 1} guesses in order.",
            {"guesses": '["word1", "word2", ...]'},
            state=op_state + "\nBOARD:\n" + public_board(),
        )
        o, fb = await ctx.ask(
            captain,
            systems[captain.seat],
            user,
            ("guesses",),
            v_guess,
            fallback=lambda: {"thought": "(fallback)", "guesses": [rng.choice(opts)]},
            phase=f"t{turn}_guess",
            form=form(
                f_multi("guesses", f"Pick 1-{number + 1} words (in click order)", opts, None, 1, number + 1),
                context=op_state,
                submit="Guess",
            ),
        )
        valid = {_norm(w): w for w in opts}
        guesses = [valid[_norm(str(x))] for x in o["guesses"]]
        results = []
        correct = 0
        for g in guesses:
            k = key[g]
            revealed[g] = k
            results.append(f"{g.upper()} {MARK[k]}")
            stats["guesses"].append({"seat": captain.seat, "team": team, "word": g, "kind": k})
            if k == team:
                correct += 1
                if remaining(team) == 0:
                    break
                continue
            break
        stats["clues"].append({"seat": spy.seat, "team": team, "number": number, "correct": correct})
        ctx.act(captain.seat, "Guesses", " → ".join(results), thought=clip(o.get("thought"), 80))
        log.append(f"{captain.label} guesses: {', '.join(results)}")

        if any(key[g] == "assassin" for g in guesses if g in revealed and revealed[g] == "assassin"):
            winner = "blue" if team == "red" else "red"
            reason = f"{team.upper()} touched the assassin"
            break
        for t in ("red", "blue"):
            if remaining(t) == 0:
                winner, reason = t, f"{t.upper()} found all their agents"
        if winner:
            break
        team = "blue" if team == "red" else "red"

    if not winner:
        winner = "red" if remaining("red") < remaining("blue") else "blue"
        reason = "Turn limit — fewer agents left"
    ctx.board("Final board", key_board())
    ctx.emit({"t": "end", "winner": winner, "reason": reason})
    return {"winner": winner, "end_reason": reason, "player_results": team_results(players, winner), "extra": stats}


def extra_stats(records: list[dict]) -> dict:
    from collections import defaultdict

    S = defaultdict(lambda: defaultdict(int))
    for rec in records:
        seats = {p["seat"]: p for p in rec["players"]}
        for p in seats.values():
            r = "spymaster" if "Spymaster" in p["role"] else "operative"
            S[p["model_name"]][f"{r}_games"] += 1
            S[p["model_name"]][f"{r}_wins"] += rec["winner"] == p["team"]
        for c in rec.get("extra", {}).get("clues", []):
            m = seats[c["seat"]]["model_name"]
            S[m]["clues"] += 1
            S[m]["clue_number"] += c["number"]
            S[m]["clue_hits"] += c["correct"]
        for g in rec.get("extra", {}).get("guesses", []):
            m = seats[g["seat"]]["model_name"]
            S[m]["guesses"] += 1
            S[m]["guess_hits"] += g["kind"] == g["team"]
            S[m]["assassin"] += g["kind"] == "assassin"
    r = lambda a, b: round(a / b, 3) if b else None
    return {
        m: {
            "spymaster_win_rate": r(s["spymaster_wins"], s["spymaster_games"]),
            "operative_win_rate": r(s["operative_wins"], s["operative_games"]),
            "avg_clue_number": round(s["clue_number"] / s["clues"], 2) if s["clues"] else None,
            "words_found_per_clue": round(s["clue_hits"] / s["clues"], 2) if s["clues"] else None,
            "guess_accuracy": r(s["guess_hits"], s["guesses"]),
            "assassin_hits": s["assassin"],
        }
        for m, s in S.items()
    }
