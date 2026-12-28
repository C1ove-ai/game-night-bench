import random
import subprocess
import sys
import time
from pathlib import Path

import httpx

ROOT = Path(__file__).resolve().parents[1]
PORT = 8799
BASE = f"http://127.0.0.1:{PORT}"


def answer(p, lang="en"):
    f = p.get("form")
    assert f and f.get("fields"), f"no form for action {p.get('action')}"
    out = {"thought": "测试笔记" if lang == "zh" else "test note"}
    for x in f["fields"]:
        t = x["type"]
        if t == "text":
            if lang == "zh":
                out[x["key"]] = "线索" if x.get("max_words", 40) <= 2 else "我觉得大家先稳一点，再观察看看。"
            else:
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


def test_custom_models(c):
    before = [m["uid"] for m in c.get(f"{BASE}/api/meta").json()["models"]]
    r = c.post(
        f"{BASE}/api/models",
        json={
            "id": "custom/test-model",
            "name": "Custom Test",
            "base_url": "https://example.invalid/v1",
            "api_key": "sk-test-dummy",
            "icon": "bot",
            "skip_test": True,
        },
    ).json()
    assert r["ok"], r
    uid = r["model"]["uid"]
    assert r["model"]["custom"] is True
    after_add = [m["uid"] for m in c.get(f"{BASE}/api/meta").json()["models"]]
    assert uid in after_add and len(after_add) == len(before) + 1
    d = c.post(f"{BASE}/api/models/delete", json={"uid": uid}).json()
    assert d["ok"], d
    after_del = [m["uid"] for m in c.get(f"{BASE}/api/meta").json()["models"]]
    assert uid not in after_del and len(after_del) == len(before)
    print("custom_models OK | add + meta + delete verified")


def play_one(c, game, lang):
    meta = c.get(f"{BASE}/api/meta").json()
    ids = [m["uid"] for m in meta["models"]][:5]
    name = "测试玩家" if lang == "zh" else "Tester"
    r = c.post(f"{BASE}/api/start", json={"game": game, "lang": lang, "opponents": ids, "name": name}).json()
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
                f"{BASE}/api/action", json={"id": st["pending"]["id"], "payload": answer(st["pending"], lang)}
            ).json()["ok"]
            actions += ok
        if st["status"] in ("finished", "crashed"):
            break
        time.sleep(0.01)
    assert st["status"] == "finished", (game, lang, st["status"], st.get("error"))
    assert st["replay_url"], "no replay"
    rp = c.get(f"{BASE}{st['replay_url']}")
    assert rp.status_code == 200 and name in rp.text
    pr = st["result"]["player_results"][str(st["you"])]
    print(
        f"{game:<12} [{lang}] OK | human actions={actions:>3} | winner={st['result']['winner']} | you won={pr['won']} "
        f"| events={len(st['events'])} | spot answers={len(st['spot'])}"
    )


def main():
    custom_path = ROOT / "custom_models.json"
    had_custom = custom_path.exists()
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
            test_custom_models(c)
            meta = c.get(f"{BASE}/api/meta").json()
            assert "en" in meta["games"] and "zh" in meta["games"]
            games = [g["key"] for g in meta["games"]["en"]]
            assert len(games) == 10, games
            for lang in ("en", "zh"):
                for game in games:
                    play_one(c, game, lang)
        print("ALL E2E TESTS PASSED")
    finally:
        srv.terminate()
        if not had_custom and custom_path.exists():
            custom_path.unlink()


if __name__ == "__main__":
    main()
