import random
import subprocess
import sys
import time
from pathlib import Path

import httpx

ROOT = Path(__file__).resolve().parents[1]
PORT = 8799
BASE = f"http://127.0.0.1:{PORT}"


def answer(p):
    f = p.get("form")
    assert f and f.get("fields"), f"no form for action {p.get('action')}"
    out = {"thought": "test note"}
    for x in f["fields"]:
        t = x["type"]
        if t == "text":
            out[x["key"]] = "banana" if x.get("max_words", 40) <= 2 else "I think we should be careful here."
        elif t == "choice":
            out[x["key"]] = random.choice(x["options"])
        elif t == "multi":
            out[x["key"]] = random.sample(x["options"], random.randint(x["min"], x["max"]))
        elif t == "number":
            out[x["key"]] = random.randint(x["min"], x["max"])
    return out


def find_key(obj, key):
    if isinstance(obj, dict):
        return key in obj or any(find_key(v, key) for v in obj.values())
    if isinstance(obj, list):
        return any(find_key(v, key) for v in obj)
    return False


def play_one(c, game):
    meta = c.get(f"{BASE}/api/meta").json()
    ids = [m["id"] for m in meta["models"]][:5]
    r = c.post(f"{BASE}/api/start", json={"game": game, "opponents": ids, "name": "Tester"}).json()
    assert r["ok"], r
    actions = 0
    for _ in range(20000):
        st = c.get(f"{BASE}/api/state").json()
        if st["status"] == "running":
            me = st["you"]
            for ev in st["events"]:
                assert ev["t"] != "setup", "setup leaked"
                vis = ev.get("visible_to")
                assert vis is None or me in vis, f"private event leaked: {ev}"
                own = ev.get("seat") == me and ev["t"] in ("speech", "action")
                if not own:
                    assert not find_key(ev, "thought") and not find_key(ev, "thoughts"), f"thought leaked: {ev}"
                assert not find_key(ev, "cards"), "quest cards leaked"
                if ev["t"] == "board":
                    assert all(int(k) == me for k in ev.get("private", {})), "other player's private board leaked"
        if st.get("pending"):
            ok = c.post(
                f"{BASE}/api/action", json={"id": st["pending"]["id"], "payload": answer(st["pending"])}
            ).json()["ok"]
            actions += ok
        if st["status"] in ("finished", "crashed"):
            break
        time.sleep(0.01)
    assert st["status"] == "finished", (game, st["status"], st.get("error"))
    assert st["replay_url"], "no replay"
    rp = c.get(f"{BASE}{st['replay_url']}")
    assert rp.status_code == 200 and "Tester" in rp.text
    pr = st["result"]["player_results"][str(st["you"])]
    print(
        f"{game:<12} OK | human actions={actions:>3} | winner={st['result']['winner']} | you won={pr['won']} "
        f"| events={len(st['events'])} | spot answers={len(st['spot'])}"
    )


def main():
    srv = subprocess.Popen([sys.executable, str(ROOT / "play_server.py"), "--mock", "--port", str(PORT)], cwd=ROOT)
    try:
        with httpx.Client(timeout=10) as c:
            for _ in range(50):
                try:
                    c.get(f"{BASE}/api/state")
                    break
                except httpx.TransportError:
                    time.sleep(0.2)
            assert "GAME NIGHT BENCH" in c.get(BASE).text
            assert "GNB" in c.get(f"{BASE}/render.js").text
            games = [g["key"] for g in c.get(f"{BASE}/api/meta").json()["games"]]
            assert len(games) == 10, games
            for game in games:
                play_one(c, game)
        print("ALL E2E TESTS PASSED")
    finally:
        srv.terminate()


if __name__ == "__main__":
    main()
