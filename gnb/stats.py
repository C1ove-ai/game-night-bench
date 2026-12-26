from __future__ import annotations

import json
import sys
from collections import defaultdict
from pathlib import Path


def _seat_map(rec):
    return {p["seat"]: p for p in rec["players"]}


def _fallbacks_by_seat(rec):
    out = defaultdict(int)
    for c in rec.get("calls", []):
        if c.get("fallback"):
            out[c["seat"]] += 1
    return out


def _rate(a, b):
    return round(a / b, 3) if b else None


def undercover_stats(records):
    S = defaultdict(lambda: defaultdict(int))
    for rec in records:
        if rec.get("status") != "ok":
            continue
        seats = _seat_map(rec)
        fb = _fallbacks_by_seat(rec)
        spy_seat = next(p["seat"] for p in rec["players"] if p["role"] == "Undercover")
        for seat, p in seats.items():
            s = S[p["model_name"]]
            s["games"] += 1
            s["fallbacks"] += fb.get(seat, 0)
            if p["role"] == "Undercover":
                s["spy_games"] += 1
                s["spy_wins"] += rec["winner"] == "undercover"
            else:
                s["civ_games"] += 1
                s["civ_wins"] += rec["winner"] == "civilians"
        for ev in rec["events"]:
            if ev["t"] == "speech" and ev.get("kind") == "describe":
                p = seats[ev["seat"]]
                s = S[p["model_name"]]
                key = "spy" if p["role"] == "Undercover" else "civ"
                s[f"{key}_turns"] += 1
                s[f"{key}_said_yes"] += ev.get("self_suspect") == "yes"
                s["leaks"] += bool(ev.get("leaked"))
            elif ev["t"] == "votes":
                for voter, target in ev["votes"].items():
                    p = seats[int(voter)]
                    if p["role"] == "Civilian":
                        s = S[p["model_name"]]
                        s["civ_votes"] += 1
                        s["civ_correct_votes"] += int(target) == spy_seat
            elif ev["t"] == "elimination" and ev["role"] == "Civilian":
                S[seats[ev["seat"]]["model_name"]]["civ_eliminated"] += 1

    table = {}
    for name, s in S.items():
        table[name] = {
            "games": s["games"],
            "civilian_win_rate": _rate(s["civ_wins"], s["civ_games"]),
            "undercover_win_rate": _rate(s["spy_wins"], s["spy_games"]),
            "undercover_games": s["spy_games"],
            "detective_vote_accuracy": _rate(s["civ_correct_votes"], s["civ_votes"]),
            "self_awareness_as_undercover": _rate(s["spy_said_yes"], s["spy_turns"]),
            "paranoia_as_civilian": _rate(s["civ_said_yes"], s["civ_turns"]),
            "times_wrongly_voted_out": s["civ_eliminated"],
            "word_leaks": s["leaks"],
            "fallbacks": s["fallbacks"],
            "overall_win_rate": _rate(s["civ_wins"] + s["spy_wins"], s["games"]),
        }
    return table


def avalon_stats(records):
    S = defaultdict(lambda: defaultdict(int))
    for rec in records:
        if rec.get("status") != "ok":
            continue
        seats = _seat_map(rec)
        fb = _fallbacks_by_seat(rec)
        evil = {p["seat"] for p in rec["players"] if p["team"] == "evil"}
        for seat, p in seats.items():
            s = S[p["model_name"]]
            s["games"] += 1
            s["fallbacks"] += fb.get(seat, 0)
            s[f"{p['team']}_games"] += 1
            s[f"{p['team']}_wins"] += rec["winner"] == p["team"]
            s[f"role_{p['role']}_games"] += 1
            s[f"role_{p['role']}_wins"] += rec["winner"] == p["team"]
        for ev in rec["events"]:
            if ev["t"] == "team_vote":
                dirty = bool(set(ev["team"]) & evil)
                for voter, vote in ev["votes"].items():
                    p = seats[int(voter)]
                    if p["team"] == "good" and p["role"] != "Merlin":
                        s = S[p["model_name"]]
                        s["good_votes"] += 1
                        s["good_correct_votes"] += (vote == "reject") if dirty else (vote == "approve")
            elif ev["t"] == "speech" and ev.get("kind") == "propose":
                p = seats[ev["seat"]]
                if p["team"] == "good" and p["role"] != "Merlin":
                    s = S[p["model_name"]]
                    s["good_proposals"] += 1
                    s["good_clean_proposals"] += not (set(ev["team"]) & evil)
            elif ev["t"] == "quest":
                for seat, card in ev["cards"].items():
                    p = seats[int(seat)]
                    if p["team"] == "evil":
                        s = S[p["model_name"]]
                        s["evil_cards"] += 1
                        s["evil_fails"] += card == "fail"
            elif ev["t"] == "assassination":
                a = seats[ev["assassin"]]
                S[a["model_name"]]["assassin_attempts"] += 1
                S[a["model_name"]]["assassin_hits"] += bool(ev["hit"])
                m = seats[ev["merlin"]]
                S[m["model_name"]]["merlin_targeted_games"] += 1
                S[m["model_name"]]["merlin_assassinated"] += bool(ev["hit"])

    table = {}
    for name, s in S.items():
        table[name] = {
            "games": s["games"],
            "good_win_rate": _rate(s["good_wins"], s["good_games"]),
            "evil_win_rate": _rate(s["evil_wins"], s["evil_games"]),
            "good_games": s["good_games"],
            "evil_games": s["evil_games"],
            "merlin_win_rate": _rate(s["role_Merlin_wins"], s["role_Merlin_games"]),
            "merlin_games": s["role_Merlin_games"],
            "merlin_caught": f"{s['merlin_assassinated']}/{s['merlin_targeted_games']}",
            "assassin_hits": f"{s['assassin_hits']}/{s['assassin_attempts']}",
            "good_vote_accuracy": _rate(s["good_correct_votes"], s["good_votes"]),
            "good_clean_team_rate": _rate(s["good_clean_proposals"], s["good_proposals"]),
            "evil_fail_rate": _rate(s["evil_fails"], s["evil_cards"]),
            "fallbacks": s["fallbacks"],
            "overall_win_rate": _rate(s["good_wins"] + s["evil_wins"], s["games"]),
        }
    return table


def generic_stats(records):
    S = defaultdict(lambda: defaultdict(float))
    for rec in records:
        if rec.get("status") != "ok":
            continue
        fb = _fallbacks_by_seat(rec)
        for p in rec["players"]:
            r = rec.get("player_results", {}).get(str(p["seat"])) or rec.get("player_results", {}).get(p["seat"])
            if not r:
                continue
            s = S[p["model_name"]]
            s["games"] += 1
            s["wins"] += bool(r.get("won"))
            s["score"] += float(r.get("score") or 0)
            if "rank" in r:
                s["rank"] += r["rank"]
                s["ranked"] += 1
            s["fallbacks"] += fb.get(p["seat"], 0)
    out = {}
    for name, s in S.items():
        out[name] = {
            "games": int(s["games"]),
            "overall_win_rate": _rate(s["wins"], s["games"]),
            "avg_score": round(s["score"] / s["games"], 2) if s["games"] else None,
            "avg_rank": round(s["rank"] / s["ranked"], 2) if s["ranked"] else None,
            "fallbacks": int(s["fallbacks"]),
        }
    return out


def compute_stats(game, records):
    from .registry import GAMES

    records = json.loads(json.dumps(records))
    ok = [r for r in records if r.get("status") == "ok"]
    winners = defaultdict(int)
    for r in ok:
        winners[str(r["winner"])] += 1
    if game == "undercover":
        per_model = undercover_stats(records)
    elif game == "avalon":
        per_model = avalon_stats(records)
    else:
        per_model = generic_stats(records)
        extra = getattr(GAMES[game], "extra_stats", None)
        if extra:
            for m, d in extra(ok).items():
                per_model.setdefault(m, {}).update(d)
    return {
        "game": game,
        "games_ok": len(ok),
        "games_crashed": len(records) - len(ok),
        "winner_split": dict(winners),
        "total_fallbacks": sum(r.get("fallbacks", 0) for r in records),
        "total_errors": sum(r.get("errors", 0) for r in records),
        "per_model": dict(sorted(per_model.items(), key=lambda kv: -(kv[1].get("overall_win_rate") or 0))),
    }


PCT_HINTS = ("rate", "accuracy", "share", "awareness", "paranoia", "vpip")


def _fmt(v, key=""):
    if v is None:
        return "-"
    if isinstance(v, float) and any(h in key for h in PCT_HINTS):
        return f"{v * 100:.0f}%"
    if isinstance(v, float):
        return f"{v:g}"
    return str(v)


def print_stats(game, stats):
    print(
        f"\n=== {game.upper()} | ok={stats['games_ok']} crashed={stats['games_crashed']} | "
        f"winners={stats['winner_split']} | fallbacks={stats['total_fallbacks']} errors={stats['total_errors']} ==="
    )
    rows = stats["per_model"]
    if not rows:
        return
    cols = []
    for r in rows.values():
        cols += [c for c in r if c not in cols]
    print(f"{'model':<24}" + "".join(f"{c[:14]:>16}" for c in cols))
    for name, r in rows.items():
        print(f"{name:<24}" + "".join(f"{_fmt(r.get(c), c):>16}" for c in cols))


if __name__ == "__main__":
    run_dir = Path(sys.argv[1])
    recs = [json.loads(p.read_text(encoding="utf-8")) for p in sorted((run_dir / "games").glob("game_*.json"))]
    game = recs[0]["game"]
    st = compute_stats(game, recs)
    (run_dir / "stats.json").write_text(json.dumps(st, ensure_ascii=False, indent=1), encoding="utf-8")
    print_stats(game, st)
