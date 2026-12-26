import glob
import json
import sys

game = sys.argv[1]
path = sorted(glob.glob(f"runs/{game}-live-*/games/game_001.json"))[-1]
g = json.load(open(path, encoding="utf-8"))
n = {p["seat"]: f"{p['model_name']}({p['role'] or 'P' + str(p['seat'])})" for p in g["players"]}
print(path, "| winner:", g["winner"], "|", g["end_reason"])
for e in g["events"]:
    t = e["t"]
    if t == "phase":
        print(f"--- {e['text']}")
    elif t == "speech":
        print(f"  {n[e['seat']]} [{e['kind']}]: {e['text'][:140]}")
    elif t == "action":
        print(f"  {n[e['seat']]} [{e['kind']}]: {e['text'][:120]}" + (f"  💬 {e['say'][:80]}" if e.get("say") else ""))
    elif t == "announce":
        print(f"  >> {e['text'][:200]}")
    elif t == "duel":
        print(
            f"  [{e['prompt']}] {n[e['a']['seat']]}: {e['a']['answer']} ({e['a']['votes']}) | {n[e['b']['seat']]}: {e['b']['answer']} ({e['b']['votes']})"
        )
    elif t == "showdown":
        print(
            f"  R{e['round']} ${e['pot']}: {n[e['a']['seat']]} {e['a']['choice'].upper()} vs {n[e['b']['seat']]} {e['b']['choice'].upper()}"
        )
    elif t == "votes":
        print(f"  VOTES {e['votes']} -> {e.get('result')}")
    elif t == "clues":
        print(
            f"  CLUES for {e['word']}: "
            + ", ".join(f"{c['clue']}{'' if c['kept'] else '(x)'}" for c in e["clues"].values())
        )
