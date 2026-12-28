from __future__ import annotations

import argparse
import glob
import json
from pathlib import Path

from gnb.human import BOT_ICON, HUMAN_ICON
from gnb.registry import GAMES, title

ROOT = Path(__file__).resolve().parent
ASSETS = ROOT / "gnb" / "assets"
ICONS = json.loads((ASSETS / "icons_bundle.json").read_text(encoding="utf-8-sig"))
ICONS["human"] = HUMAN_ICON
ICONS["bot"] = BOT_ICON

TEMPLATE = r"""<!DOCTYPE html>
<html lang="__LANG__">
<head>
<meta charset="UTF-8" />
<meta name="viewport" content="width=device-width, initial-scale=1.0" />
<title>__TITLE__</title>
<script src="https://cdn.tailwindcss.com"></script>
<style>
  body { background:#f8fafc; color:#0f172a; font-family: system-ui,-apple-system,"Segoe UI","PingFang SC","Microsoft YaHei",Helvetica,Arial,sans-serif; }
  .thought, .role { display:none; } .show-thoughts .thought { display:block; } .show-roles .role { display:inline-flex; }
</style>
<script>__RENDER_JS__</script>
</head>
<body class="show-roles">
<div class="max-w-4xl mx-auto p-5 space-y-4">
  <header class="bg-white border border-slate-300 rounded-2xl p-5 flex flex-col gap-3">
    <div class="flex items-start justify-between gap-4">
      <div>
        <div class="flex items-center gap-2"><span class="w-2 h-9 rounded bg-rose-600"></span><h1 id="title" class="text-2xl font-black tracking-tight"></h1></div>
        <p id="subtitle" class="text-sm text-slate-600 mt-1 font-semibold"></p>
      </div>
      <div id="winner" class="text-right"></div>
    </div>
    <div class="flex flex-wrap gap-2 text-xs font-bold">
      <button id="t-roles" class="px-3 py-1.5 rounded-lg bg-slate-900 text-white"></button>
      <button id="t-thoughts" class="px-3 py-1.5 rounded-lg border border-slate-300 bg-white"></button>
    </div>
  </header>
  <section id="players" class="grid grid-cols-3 md:grid-cols-6 gap-2"></section>
  <section id="timeline" class="space-y-3"></section>
</div>
<script>
const GAME = __DATA__;
const META = __META__;
const ICONS = __ICONS__;
const LANG = GAME.lang === "zh" ? "zh" : "en";
const ZH = LANG === "zh";
const UI = ZH ? {
  winner: "获胜方",
  civ: "平民词",
  und: "卧底词",
  quests: "任务",
  loc: "地点",
  teamScore: "团队得分",
  human: "真人玩家",
  pts: "分",
  win: "🏆 胜",
  rolesOn: "身份：显示",
  rolesOff: "身份：隐藏",
  thoughtsOn: "内心独白：显示",
  thoughtsOff: "内心独白：隐藏",
  spotTitle: (seat, c, n) => `🤖 AI 能找出真人玩家（${GNB.lbl(seat)}）吗？→ ${c}/${n} 猜中`,
  noGuess: "未猜测",
} : {
  winner: "WINNER",
  civ: "Civilians",
  und: "Undercover",
  quests: "Quests",
  loc: "Location",
  teamScore: "Team score",
  human: "Human",
  pts: "pts",
  win: "🏆 WIN",
  rolesOn: "Roles: shown",
  rolesOff: "Roles: hidden",
  thoughtsOn: "Inner thoughts: shown",
  thoughtsOff: "Inner thoughts: hidden",
  spotTitle: (seat, c, n) => `🤖 CAN THE AIs SPOT THE HUMAN (${GNB.lbl(seat)})? → ${c}/${n} caught them`,
  noGuess: "no guess",
};

const { esc } = GNB;
const players = GAME.players.map(p => ({ ...p, is_you: GAME.human_seat === p.seat }));
GNB.init(players, ICONS, LANG);

document.getElementById("title").textContent = `${META.emoji} ${ZH ? META.title : META.title.toUpperCase()}`;
let sub = GAME.game_id;
if (GAME.word_pair) sub += ` · ${UI.civ}: "${GAME.word_pair.civilian}" vs ${UI.und}: "${GAME.word_pair.undercover}"`;
if (GAME.quest_results) sub += ` · ${UI.quests}: ${GAME.quest_results.map(r => r ? "✅" : "❌").join(" ")}`;
if (GAME.location) sub += ` · ${UI.loc}: ${GAME.location}`;
if (GAME.team_score !== undefined) sub += ` · ${UI.teamScore}: ${GAME.team_score}`;
if (GAME.human_seat) sub += ` · 🧑 ${UI.human}: ${GNB.lbl(GAME.human_seat)}`;
document.getElementById("subtitle").textContent = sub;
const winLabel = GNB.teamName(GAME.winner || "?");
document.getElementById("winner").innerHTML = `<div class="text-xs font-black text-slate-500">${UI.winner}</div>
  <div class="text-xl font-black text-rose-700">${esc(ZH ? winLabel : String(winLabel).toUpperCase())}</div>
  <div class="text-xs text-slate-600 font-semibold max-w-[240px]">${esc(GAME.end_reason)}</div>`;

const pr = GAME.player_results || {};
document.getElementById("players").innerHTML = players.map(p => {
  const r = pr[String(p.seat)] || {};
  return `<div class="bg-white border ${p.is_you ? "border-rose-400 border-2" : "border-slate-300"} rounded-xl p-2 flex flex-col items-center text-center gap-1 ${r.won ? "ring-2 ring-emerald-400" : ""}">
    ${GNB.icon(p.icon, 40)}<div class="text-xs font-black">${GNB.lbl(p.seat)}${p.is_you ? " 🧑" : ""}</div>
    <div class="text-[11px] text-slate-600 font-semibold leading-tight">${esc(p.model_name)}</div>
    ${GNB.roleBadge(p.seat)}${p.word ? `<div class="role text-[11px] font-bold text-slate-500">"${esc(p.word)}"</div>` : ""}
    ${r.score !== undefined && r.rank ? `<div class="text-[11px] font-black">${Math.round(r.score)} ${UI.pts} · #${r.rank}</div>` : ""}
    ${r.won ? `<div class="text-[11px] font-black text-emerald-700">${UI.win}</div>` : ""}</div>`;
}).join("");

const out = GAME.events.map(GNB.renderEvent);
if (GAME.spot_the_human && GAME.spot_the_human.length) {
  const caught = GAME.spot_the_human.filter(s => s.correct).length;
  out.push(`<div class="bg-white border-2 border-slate-900 rounded-xl p-4 mt-4">
    <div class="text-lg font-black">${UI.spotTitle(GAME.human_seat, caught, GAME.spot_the_human.length)}</div>
    <div class="mt-2 space-y-1.5">${GAME.spot_the_human.map(s => `<div class="flex items-start gap-2">${GNB.seatIcon(s.seat, 26)}<div class="text-sm"><b>${esc(s.model_name)}</b> → ${s.guess ? GNB.lbl(s.guess) : UI.noGuess} ${s.correct ? "🎯" : "❌"} <span class="text-slate-500">(${s.confidence ?? "?"}%) "${esc(s.tell)}"</span><div class="thought text-[12px] italic text-slate-500">🧠 ${esc(s.thought)}</div></div></div>`).join("")}</div></div>`);
}
document.getElementById("timeline").innerHTML = out.join("");

const tr = document.getElementById("t-roles"), tt = document.getElementById("t-thoughts");
const style = on => `px-3 py-1.5 rounded-lg ${on ? "bg-slate-900 text-white" : "border border-slate-300 bg-white"}`;
tr.textContent = UI.rolesOn;
tt.textContent = UI.thoughtsOff;
tr.onclick = () => { const on = document.body.classList.toggle("show-roles"); tr.textContent = on ? UI.rolesOn : UI.rolesOff; tr.className = style(on); };
tt.onclick = () => { const on = document.body.classList.toggle("show-thoughts"); tt.textContent = on ? UI.thoughtsOn : UI.thoughtsOff; tt.className = style(on); };
</script>
</body>
</html>"""


def _safe(obj) -> str:
    return json.dumps(obj, ensure_ascii=False).replace("</", "<\\/")


def export(game_path: Path, out_path: Path | None = None) -> Path:
    game = json.loads(game_path.read_text(encoding="utf-8"))
    game.pop("calls", None)
    lang = game.get("lang", "en")
    mod = GAMES.get(game["game"])
    meta = {"title": title(mod, lang) if mod else game["game"], "emoji": mod.EMOJI if mod else "🎲"}
    out_path = out_path or game_path.with_suffix(".replay.html")
    html = (
        TEMPLATE.replace("__LANG__", "zh-CN" if lang == "zh" else "en")
        .replace("__TITLE__", f"Game Night Bench · {game['game_id']}")
        .replace("__RENDER_JS__", (ASSETS / "render.js").read_text(encoding="utf-8"))
        .replace("__DATA__", _safe(game))
        .replace("__META__", _safe(meta))
        .replace("__ICONS__", _safe(ICONS))
    )
    out_path.write_text(html, encoding="utf-8")
    return out_path


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("game_json", nargs="+")
    ap.add_argument("-o", "--out")
    a = ap.parse_args()
    paths = [Path(p) for g in a.game_json for p in (glob.glob(g) or [g])]
    for p in paths:
        if p.name.endswith(".json"):
            print(f"Wrote {export(p, Path(a.out) if a.out and len(paths) == 1 else None)}")
