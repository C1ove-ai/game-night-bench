window.GNB = (function () {
  let ICONS = {}, P = {};
  const esc = s => String(s ?? "").replace(/[&<>"']/g, c => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
  const ROLE_STYLE = {
    "Undercover": "bg-rose-100 text-rose-700 border-rose-300", "Civilian": "bg-slate-100 text-slate-700 border-slate-300",
    "Merlin": "bg-sky-100 text-sky-800 border-sky-300", "Percival": "bg-indigo-100 text-indigo-800 border-indigo-300",
    "Loyal Servant": "bg-slate-100 text-slate-700 border-slate-300", "Morgana": "bg-rose-100 text-rose-700 border-rose-300",
    "Assassin": "bg-rose-200 text-rose-800 border-rose-400", "Werewolf": "bg-rose-200 text-rose-800 border-rose-400",
    "Seer": "bg-violet-100 text-violet-800 border-violet-300", "Doctor": "bg-emerald-100 text-emerald-800 border-emerald-300",
    "Villager": "bg-slate-100 text-slate-700 border-slate-300", "Spy": "bg-rose-200 text-rose-800 border-rose-400",
    "Agent": "bg-sky-100 text-sky-800 border-sky-300",
    "Red Spymaster": "bg-red-600 text-white border-red-700", "Red Operative": "bg-red-100 text-red-700 border-red-300",
    "Blue Spymaster": "bg-blue-600 text-white border-blue-700", "Blue Operative": "bg-blue-100 text-blue-700 border-blue-300",
  };
  function init(players, icons) { ICONS = icons; P = Object.fromEntries(players.map(p => [p.seat, p])); }
  function icon(key, size = 34) {
    const ic = ICONS[key] || ICONS.openai;
    return `<span class="ico inline-flex items-center justify-center rounded-full bg-white border border-slate-300 shrink-0" style="width:${size}px;height:${size}px;padding:${size * 0.17}px"><svg viewBox="${ic.viewBox}" xmlns="http://www.w3.org/2000/svg" fill="currentColor" style="width:100%;height:100%;color:#0f172a">${ic.inner}</svg></span>`;
  }
  const seatIcon = (seat, size) => icon((P[seat] || {}).icon, size);
  function roleBadge(seat) {
    const r = (P[seat] || {}).role;
    return r ? `<span class="role inline-flex items-center px-1.5 py-0.5 rounded border text-[11px] font-black ${ROLE_STYLE[r] || "bg-slate-100 border-slate-300"}">${esc(r)}</span>` : "";
  }
  function who(seat) {
    const p = P[seat] || {};
    return `<b>Player ${seat}</b> <span class="text-slate-500 font-semibold">· ${esc(p.model_name)}</span>${p.is_you ? ' <b class="text-rose-600">(you)</b>' : ""} ${roleBadge(seat)}`;
  }
  function chip(seat) {
    const p = P[seat] || {};
    return `<span class="inline-flex items-center gap-1 px-1.5 py-0.5 rounded-full bg-white border ${p.is_you ? "border-rose-400" : "border-slate-300"} text-xs font-bold">${seatIcon(seat, 18)}P${seat}</span>`;
  }
  const thought = t => t && t !== "(human)" ? `<div class="thought mt-1 ml-1 text-[13px] italic text-slate-500 border-l-2 border-amber-300 pl-2">🧠 ${esc(t)}</div>` : "";
  const lock = ev => ev.visible_to ? `<span class="ml-1 px-1.5 py-0.5 rounded bg-slate-800 text-white text-[10px] font-black">🔒 PRIVATE</span>` : "";
  const valueChip = v => (typeof v === "number" || /^\d+$/.test(String(v))) ? chip(+v) : /^Player \d+$/.test(String(v)) ? chip(+String(v).split(" ")[1]) :
    `<b class="text-xs ${["approve", "split", "success", "A"].includes(v) ? "text-emerald-700" : ["reject", "steal", "fail"].includes(v) ? "text-rose-600" : "text-slate-700"}">${esc(v)}</b>`;
  const thoughtsBlock = th => {
    const rows = Object.entries(th || {}).filter(([, t]) => t && t !== "(human)").map(([s, t]) => `<div><b>P${s}:</b> ${esc(t)}</div>`).join("");
    return rows ? `<div class="thought mt-2 text-[12px] italic text-slate-600 space-y-0.5">${rows}</div>` : "";
  };
  const ANN = { good: "bg-emerald-50 border-emerald-300 text-emerald-800", bad: "bg-rose-50 border-rose-300 text-rose-800", info: "bg-slate-50 border-slate-300 text-slate-700" };

  function renderEvent(ev) {
    switch (ev.t) {
      case "phase":
        return `<div class="pt-2"><span class="inline-block px-3 py-1 rounded-full bg-slate-900 text-white text-xs font-black tracking-wide">${esc(ev.text.toUpperCase())}</span></div>`;
      case "speech": {
        const p = P[ev.seat] || {};
        const team = ev.team ? `<div class="mt-2 flex flex-wrap items-center gap-1 text-xs font-bold text-slate-600">Team: ${ev.team.map(chip).join("")}</div>` : "";
        const kind = { describe: "Description", propose: "Leader proposal", discuss: "Discussion", evil_whisper: "🤫 Whisper to the Assassin" }[ev.kind] || ev.kind;
        const flag = (ev.leaked ? ' <b class="text-rose-600">SAID THE SECRET WORD!</b>' : "") + (ev.self_suspect === "yes" ? ' <span class="thought text-[11px] font-black text-amber-600">(thinks they\'re the Undercover)</span>' : "");
        return `<div class="flex gap-3">${seatIcon(ev.seat, 34)}<div class="flex-1 min-w-0">
          <div class="text-xs mb-1">${who(ev.seat)} <span class="text-slate-400">· ${esc(kind)}</span>${lock(ev)}${flag}</div>
          <div class="${p.is_you ? "bg-rose-50 border-rose-200" : "bg-white border-slate-300"} border rounded-2xl rounded-tl-sm px-4 py-2 text-[15px] font-medium break-words">${esc(ev.text) || "<i class='text-slate-400'>(silent)</i>"}${team}</div>${thought(ev.thought)}</div></div>`;
      }
      case "action": {
        const sayB = ev.say ? `<div class="mt-1 inline-block bg-white border border-slate-300 rounded-2xl rounded-tl-sm px-3 py-1 text-sm font-medium">💬 ${esc(ev.say)}</div>` : "";
        return `<div class="flex gap-3 items-start">${seatIcon(ev.seat, 28)}<div class="flex-1 min-w-0">
          <div class="text-xs">${who(ev.seat)} <span class="text-slate-400">· ${esc(ev.kind)}</span>${lock(ev)}</div>
          <div class="text-[15px] font-black">${esc(ev.text)}</div>${sayB}${thought(ev.thought)}</div></div>`;
      }
      case "announce":
        return `<div class="rounded-xl border px-3 py-2 text-sm font-bold ${ANN[ev.style] || ANN.info}">${esc(ev.text)}${lock(ev)}</div>`;
      case "board": {
        const priv = Object.entries(ev.private || {}).map(([s, t]) => `<div class="mt-1 text-rose-700">🔒 ${P[s] && P[s].is_you ? "" : "P" + s + " · "}${esc(t)}</div>`).join("");
        return `<div class="rounded-xl border border-slate-300 bg-slate-50 p-3"><div class="text-[11px] font-black text-slate-500 mb-1">📋 ${esc(ev.title)}</div>
          <pre class="whitespace-pre-wrap text-[12.5px] font-mono leading-relaxed">${esc(ev.text)}</pre><div class="text-[12.5px] font-mono">${priv}</div></div>`;
      }
      case "votes": {
        const rows = Object.entries(ev.votes).map(([v, t]) => `<span class="inline-flex items-center gap-1 mr-3">${chip(+v)}→${valueChip(t)}</span>`).join("");
        const title = ev.title || `Round ${ev.round} vote`;
        const result = ev.result || (ev.eliminated ? `Player ${ev.eliminated} eliminated` : (ev.round ? "tie, nobody eliminated" : ""));
        return `<div class="bg-amber-50 border border-amber-200 rounded-xl p-3"><div class="text-xs font-black text-amber-800 mb-1.5">🗳️ ${esc(title.toUpperCase())}${result ? " → " + esc(result) : ""}</div>
          <div class="flex flex-wrap gap-y-1.5">${rows}</div>${thoughtsBlock(ev.thoughts)}</div>`;
      }
      case "team_vote": {
        const rows = Object.entries(ev.votes).map(([s, v]) => `<span class="inline-flex items-center gap-1 mr-3">${chip(+s)}${valueChip(v)}</span>`).join("");
        return `<div class="bg-slate-100 border border-slate-300 rounded-xl p-3"><div class="text-xs font-black mb-1.5 ${ev.approved ? "text-emerald-700" : "text-rose-600"}">🗳️ TEAM VOTE → ${ev.approved ? "APPROVED" : "REJECTED"}</div>
          <div class="flex flex-wrap gap-y-1.5">${rows}</div>${thoughtsBlock(ev.thoughts)}</div>`;
      }
      case "quest": {
        const cards = Object.entries(ev.cards || {}).map(([s, c]) => `<span class="role inline-flex items-center gap-1 mr-2">${chip(+s)}<b class="${c === "fail" ? "text-rose-600" : "text-emerald-700"}">${c}</b></span>`).join("");
        return `<div class="rounded-xl p-3 border ${ev.success ? "bg-emerald-50 border-emerald-300" : "bg-rose-50 border-rose-300"}">
          <div class="text-sm font-black ${ev.success ? "text-emerald-800" : "text-rose-700"}">${ev.success ? "✅" : "❌"} QUEST ${ev.quest} ${ev.success ? "SUCCEEDED" : "FAILED"} · ${ev.fails} fail card(s) · team ${ev.team.map(chip).join(" ")}</div>
          <div class="mt-1 text-xs">${cards}</div>${thoughtsBlock(ev.thoughts)}</div>`;
      }
      case "elimination":
        if (ev.reason === "killed" || ev.reason === "voted_out" && !P[ev.seat]) return "";
        return `<div class="text-sm font-black ${["Undercover", "Werewolf", "Spy"].includes(ev.role) ? "text-rose-700" : "text-slate-600"}">${ev.reason === "leaked_word" ? "💥" : "☠️"} Player ${ev.seat} is out${ev.role ? " — they were " + esc(ev.role) : ""}${ev.reason === "leaked_word" ? " (said their own word)" : ""}.</div>`;
      case "assassination":
        return `<div class="rounded-xl p-3 border-2 ${ev.hit ? "border-rose-500 bg-rose-50" : "border-sky-500 bg-sky-50"}">
          <div class="flex items-center gap-2 text-sm">${seatIcon(ev.assassin, 28)} ${who(ev.assassin)}</div>
          <div class="mt-1 text-[15px] font-semibold">🗡️ "${esc(ev.text)}" → targets ${chip(ev.target)}</div>${thought(ev.thought)}
          <div class="mt-1 text-base font-black ${ev.hit ? "text-rose-700" : "text-sky-700"}">${ev.hit ? "MERLIN FOUND — EVIL STEALS THE WIN" : "MISSED!" + (ev.merlin ? " The real Merlin was Player " + ev.merlin : "")}</div></div>`;
      case "clues": {
        const rows = Object.entries(ev.clues).map(([s, c]) => `<span class="inline-flex items-center gap-1 mr-3 mb-1">${chip(+s)}<b class="${c.kept ? "text-emerald-700" : "text-rose-500 line-through"}">${esc(c.clue)}</b></span>`).join("");
        return `<div class="bg-violet-50 border border-violet-200 rounded-xl p-3"><div class="text-xs font-black text-violet-800 mb-1.5">🧾 CLUES FOR "${esc(String(ev.word).toUpperCase())}" (guesser: Player ${ev.guesser})${lock(ev)}</div>
          <div class="flex flex-wrap">${rows}</div>${thoughtsBlock(ev.thoughts)}</div>`;
      }
      case "duel": {
        const side = (d, other) => `<div class="flex-1 rounded-xl border-2 ${d.votes > other.votes ? "border-emerald-500 bg-emerald-50" : "border-slate-200 bg-white"} p-3">
          <div class="flex items-center gap-2 text-xs">${seatIcon(d.seat, 24)}${who(d.seat)}</div>
          <div class="mt-1 text-[15px] font-bold">"${esc(d.answer)}"</div>
          <div class="text-xs font-black mt-1 ${d.votes > other.votes ? "text-emerald-700" : "text-slate-500"}">${"👍".repeat(d.votes) || "0 votes"}</div>${thought(d.thought)}</div>`;
        return `<div class="bg-white border border-slate-300 rounded-xl p-3"><div class="text-sm font-black mb-2">🎤 "${esc(ev.prompt)}"${ev.unanimous ? ' <span class="text-rose-600">· PUNCHLINE!</span>' : ""}</div>
          <div class="flex gap-2">${side(ev.a, ev.b)}${side(ev.b, ev.a)}</div>${thoughtsBlock(ev.thoughts)}</div>`;
      }
      case "showdown": {
        const side = d => `<div class="flex-1 rounded-xl border-2 ${d.choice === "steal" ? "border-rose-400 bg-rose-50" : "border-emerald-400 bg-emerald-50"} p-3">
          <div class="flex items-center gap-2 text-xs">${seatIcon(d.seat, 24)}${who(d.seat)}</div>
          <div class="mt-1 text-lg font-black ${d.choice === "steal" ? "text-rose-700" : "text-emerald-700"}">${d.choice === "steal" ? "🔪 STEAL" : "🤝 SPLIT"} · +$${Math.round(d.gain)}</div>${thought(d.thought)}</div>`;
        return `<div class="bg-white border border-slate-300 rounded-xl p-3"><div class="text-xs font-black mb-2">💰 ROUND ${ev.round} · POT $${ev.pot}</div><div class="flex gap-2">${side(ev.a)}${side(ev.b)}</div></div>`;
      }
      case "scores": {
        const rows = Object.entries(ev.scores).sort((a, b) => b[1] - a[1]).map(([s, v]) => `<span class="inline-flex items-center gap-1 mr-3">${chip(+s)}<b>${Math.round(v)}</b></span>`).join("");
        return `<div class="bg-slate-900 text-white rounded-xl p-3"><div class="text-[11px] font-black text-slate-300 mb-1.5">🏆 ${esc(ev.title.toUpperCase())}</div><div class="flex flex-wrap gap-y-1.5 text-slate-900">${rows}</div></div>`;
      }
      case "end":
        return `<div class="text-center pt-1"><span class="inline-block px-4 py-2 rounded-xl bg-slate-900 text-white font-black">🏁 ${esc(String(ev.winner).toUpperCase())} · ${esc(ev.reason)}</span></div>`;
      default:
        return "";
    }
  }
  return { init, icon, seatIcon, chip, who, roleBadge, renderEvent, esc };
})();
