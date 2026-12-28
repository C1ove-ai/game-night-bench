window.GNB = (function () {
  let ICONS = {}, P = {}, LANG = "en";
  const esc = s => String(s ?? "").replace(/[&<>"']/g, c => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
  const STR = {
    en: {
      you: "(you)", team: "Team:", private: "🔒 PRIVATE", silent: "(silent)", leaked: "SAID THE SECRET WORD!",
      thinksUC: "(thinks they're the Undercover)", describe: "Description", propose: "Leader proposal", discuss: "Discussion",
      whisper: "🤫 Whisper to the Assassin", roundVote: "Round {r} vote", tie: "tie, nobody eliminated", elim: "Player {s} eliminated",
      teamVote: "🗳️ TEAM VOTE →", approved: "APPROVED", rejected: "REJECTED", quest: "QUEST {q}", succeeded: "SUCCEEDED", failed: "FAILED",
      failCards: "{n} fail card(s)", teamWord: "team", out: "{p} is out", wasRole: " — they were {r}", ownWord: " (said their own word)",
      targets: "→ targets", merlinFound: "MERLIN FOUND — EVIL STEALS THE WIN", missed: "MISSED!", realMerlin: " The real Merlin was {p}",
      cluesFor: '🧾 CLUES FOR "{w}" (guesser: {p})', punch: "PUNCHLINE!", noVotes: "0 votes", round: "ROUND {r}", pot: "POT {pot}",
      steal: "🔪 STEAL", split: "🤝 SPLIT", money: "$",
    },
    zh: {
      you: "（你）", team: "队伍：", private: "🔒 私密", silent: "（沉默）", leaked: "说出了自己的词！",
      thinksUC: "（怀疑自己是卧底）", describe: "描述", propose: "队长提议", discuss: "讨论",
      whisper: "🤫 悄悄告诉刺客", roundVote: "第{r}轮投票", tie: "平票，无人出局", elim: "{s}号出局",
      teamVote: "🗳️ 组队投票 →", approved: "通过", rejected: "否决", quest: "任务 {q}", succeeded: "成功", failed: "失败",
      failCards: "{n} 张失败牌", teamWord: "队伍", out: "{p} 出局", wasRole: "——身份是{r}", ownWord: "（说出了自己的词）",
      targets: "→ 刺杀", merlinFound: "梅林被刺中——坏人翻盘获胜", missed: "刺杀失败！", realMerlin: "真正的梅林是 {p}",
      cluesFor: "🧾 “{w}”的线索（猜词者：{p}）", punch: "全票神回复！", noVotes: "0 票", round: "第 {r} 轮", pot: "奖池 {pot}",
      steal: "🔪 独吞", split: "🤝 平分", money: "¥",
    },
  };
  const ROLE_ZH = {
    "Undercover": "卧底", "Civilian": "平民", "Merlin": "梅林", "Percival": "派西维尔", "Loyal Servant": "忠臣",
    "Morgana": "莫甘娜", "Assassin": "刺客", "Werewolf": "狼人", "Seer": "预言家", "Doctor": "医生", "Villager": "村民",
    "Spy": "间谍", "Agent": "特工", "Red Spymaster": "红队队长", "Red Operative": "红队特工",
    "Blue Spymaster": "蓝队队长", "Blue Operative": "蓝队特工",
  };
  const TOKEN_ZH = {
    approve: "赞成", reject: "反对", success: "成功", fail: "失败", split: "平分", steal: "独吞", bid: "叫数", liar: "开！",
    fold: "弃牌", check: "过牌", call: "跟注", raise: "加注", yes: "是", no: "否", unsure: "不确定", PASS: "跳过",
  };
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
  const s = (k, kw = {}) => (STR[LANG][k] ?? STR.en[k]).replace(/\{(\w+)\}/g, (_, x) => kw[x] ?? "");
  const lbl = seat => LANG === "zh" ? `${seat}号` : `Player ${seat}`;
  const roleName = r => LANG === "zh" ? (ROLE_ZH[r] || r) : r;
  const token = v => LANG === "zh" ? (TOKEN_ZH[v] || v) : v;
  const TEAM_ZH = { good: "好人", evil: "坏人", civilians: "平民", undercover: "卧底", wolves: "狼人", village: "村民", spy: "间谍", agents: "特工", red: "红队", blue: "蓝队" };
  const teamName = w => LANG === "zh" ? (TEAM_ZH[w] ? TEAM_ZH[w] + "获胜" : String(w)) : String(w).toUpperCase();
  function init(players, icons, lang) { ICONS = icons; P = Object.fromEntries(players.map(p => [p.seat, p])); LANG = lang || "en"; }
  function icon(key, size = 34) {
    const ic = ICONS[key] || ICONS.bot || ICONS.openai;
    return `<span class="ico inline-flex items-center justify-center rounded-full bg-white border border-slate-300 shrink-0" style="width:${size}px;height:${size}px;padding:${size * 0.17}px"><svg viewBox="${ic.viewBox}" xmlns="http://www.w3.org/2000/svg" fill="currentColor" style="width:100%;height:100%;color:#0f172a">${ic.inner}</svg></span>`;
  }
  const seatIcon = (seat, size) => icon((P[seat] || {}).icon, size);
  function roleBadge(seat) {
    const r = (P[seat] || {}).role;
    return r ? `<span class="role inline-flex items-center px-1.5 py-0.5 rounded border text-[11px] font-black ${ROLE_STYLE[r] || "bg-slate-100 border-slate-300"}">${esc(roleName(r))}</span>` : "";
  }
  function who(seat) {
    const p = P[seat] || {};
    return `<b>${lbl(seat)}</b> <span class="text-slate-500 font-semibold">· ${esc(p.model_name)}</span>${p.is_you ? ` <b class="text-rose-600">${s("you")}</b>` : ""} ${roleBadge(seat)}`;
  }
  function chip(seat) {
    const p = P[seat] || {};
    return `<span class="inline-flex items-center gap-1 px-1.5 py-0.5 rounded-full bg-white border ${p.is_you ? "border-rose-400" : "border-slate-300"} text-xs font-bold">${seatIcon(seat, 18)}${LANG === "zh" ? seat + "号" : "P" + seat}</span>`;
  }
  const thought = t => t && t !== "(human)" ? `<div class="thought mt-1 ml-1 text-[13px] italic text-slate-500 border-l-2 border-amber-300 pl-2">🧠 ${esc(t)}</div>` : "";
  const lock = ev => ev.visible_to ? `<span class="ml-1 px-1.5 py-0.5 rounded bg-slate-800 text-white text-[10px] font-black">${s("private")}</span>` : "";
  const isSeat = v => typeof v === "number" || /^\d+$/.test(String(v)) || /^(Player \d+|\d+号)$/.test(String(v));
  const seatNum = v => +String(v).match(/\d+/)[0];
  const valueChip = v => isSeat(v) ? chip(seatNum(v)) :
    `<b class="text-xs ${["approve", "split", "success", "A"].includes(v) ? "text-emerald-700" : ["reject", "steal", "fail"].includes(v) ? "text-rose-600" : "text-slate-700"}">${esc(token(v))}</b>`;
  const thoughtsBlock = th => {
    const rows = Object.entries(th || {}).filter(([, t]) => t && t !== "(human)").map(([k, t]) => `<div><b>${LANG === "zh" ? k + "号" : "P" + k}:</b> ${esc(t)}</div>`).join("");
    return rows ? `<div class="thought mt-2 text-[12px] italic text-slate-600 space-y-0.5">${rows}</div>` : "";
  };
  const ANN = { good: "bg-emerald-50 border-emerald-300 text-emerald-800", bad: "bg-rose-50 border-rose-300 text-rose-800", info: "bg-slate-50 border-slate-300 text-slate-700" };

  function renderEvent(ev) {
    switch (ev.t) {
      case "phase":
        return `<div class="pt-2"><span class="inline-block px-3 py-1 rounded-full bg-slate-900 text-white text-xs font-black tracking-wide">${esc(LANG === "zh" ? ev.text : ev.text.toUpperCase())}</span></div>`;
      case "speech": {
        const p = P[ev.seat] || {};
        const team = ev.team ? `<div class="mt-2 flex flex-wrap items-center gap-1 text-xs font-bold text-slate-600">${s("team")} ${ev.team.map(chip).join("")}</div>` : "";
        const kind = { describe: s("describe"), propose: s("propose"), discuss: s("discuss"), evil_whisper: s("whisper") }[ev.kind] || ev.kind;
        const flag = (ev.leaked ? ` <b class="text-rose-600">${s("leaked")}</b>` : "") + (ev.self_suspect === "yes" ? ` <span class="thought text-[11px] font-black text-amber-600">${s("thinksUC")}</span>` : "");
        return `<div class="flex gap-3">${seatIcon(ev.seat, 34)}<div class="flex-1 min-w-0">
          <div class="text-xs mb-1">${who(ev.seat)} <span class="text-slate-400">· ${esc(kind)}</span>${lock(ev)}${flag}</div>
          <div class="${p.is_you ? "bg-rose-50 border-rose-200" : "bg-white border-slate-300"} border rounded-2xl rounded-tl-sm px-4 py-2 text-[15px] font-medium break-words">${esc(ev.text) || `<i class='text-slate-400'>${s("silent")}</i>`}${team}</div>${thought(ev.thought)}</div></div>`;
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
        const priv = Object.entries(ev.private || {}).map(([k, t]) => `<div class="mt-1 text-rose-700">🔒 ${P[k] && P[k].is_you ? "" : lbl(k) + " · "}${esc(t)}</div>`).join("");
        return `<div class="rounded-xl border border-slate-300 bg-slate-50 p-3"><div class="text-[11px] font-black text-slate-500 mb-1">📋 ${esc(ev.title)}</div>
          <pre class="whitespace-pre-wrap text-[12.5px] font-mono leading-relaxed">${esc(ev.text)}</pre><div class="text-[12.5px] font-mono">${priv}</div></div>`;
      }
      case "votes": {
        const rows = Object.entries(ev.votes).map(([v, t]) => `<span class="inline-flex items-center gap-1 mr-3">${chip(+v)}→${valueChip(t)}</span>`).join("");
        const title = ev.title || s("roundVote", { r: ev.round });
        const result = ev.result || (ev.eliminated ? s("elim", { s: ev.eliminated }) : (ev.round ? s("tie") : ""));
        return `<div class="bg-amber-50 border border-amber-200 rounded-xl p-3"><div class="text-xs font-black text-amber-800 mb-1.5">🗳️ ${esc(LANG === "zh" ? title : title.toUpperCase())}${result ? " → " + esc(result) : ""}</div>
          <div class="flex flex-wrap gap-y-1.5">${rows}</div>${thoughtsBlock(ev.thoughts)}</div>`;
      }
      case "team_vote": {
        const rows = Object.entries(ev.votes).map(([k, v]) => `<span class="inline-flex items-center gap-1 mr-3">${chip(+k)}${valueChip(v)}</span>`).join("");
        return `<div class="bg-slate-100 border border-slate-300 rounded-xl p-3"><div class="text-xs font-black mb-1.5 ${ev.approved ? "text-emerald-700" : "text-rose-600"}">${s("teamVote")} ${ev.approved ? s("approved") : s("rejected")}</div>
          <div class="flex flex-wrap gap-y-1.5">${rows}</div>${thoughtsBlock(ev.thoughts)}</div>`;
      }
      case "quest": {
        const cards = Object.entries(ev.cards || {}).map(([k, c]) => `<span class="role inline-flex items-center gap-1 mr-2">${chip(+k)}<b class="${c === "fail" ? "text-rose-600" : "text-emerald-700"}">${esc(token(c))}</b></span>`).join("");
        return `<div class="rounded-xl p-3 border ${ev.success ? "bg-emerald-50 border-emerald-300" : "bg-rose-50 border-rose-300"}">
          <div class="text-sm font-black ${ev.success ? "text-emerald-800" : "text-rose-700"}">${ev.success ? "✅" : "❌"} ${s("quest", { q: ev.quest })} ${ev.success ? s("succeeded") : s("failed")} · ${s("failCards", { n: ev.fails })} · ${s("teamWord")} ${ev.team.map(chip).join(" ")}</div>
          <div class="mt-1 text-xs">${cards}</div>${thoughtsBlock(ev.thoughts)}</div>`;
      }
      case "elimination":
        if (ev.reason === "killed") return "";
        return `<div class="text-sm font-black ${["Undercover", "Werewolf", "Spy"].includes(ev.role) ? "text-rose-700" : "text-slate-600"}">${ev.reason === "leaked_word" ? "💥" : "☠️"} ${s("out", { p: lbl(ev.seat) })}${ev.role ? s("wasRole", { r: esc(roleName(ev.role)) }) : ""}${ev.reason === "leaked_word" ? s("ownWord") : ""}</div>`;
      case "assassination":
        return `<div class="rounded-xl p-3 border-2 ${ev.hit ? "border-rose-500 bg-rose-50" : "border-sky-500 bg-sky-50"}">
          <div class="flex items-center gap-2 text-sm">${seatIcon(ev.assassin, 28)} ${who(ev.assassin)}</div>
          <div class="mt-1 text-[15px] font-semibold">🗡️ "${esc(ev.text)}" ${s("targets")} ${chip(ev.target)}</div>${thought(ev.thought)}
          <div class="mt-1 text-base font-black ${ev.hit ? "text-rose-700" : "text-sky-700"}">${ev.hit ? s("merlinFound") : s("missed") + (ev.merlin ? s("realMerlin", { p: lbl(ev.merlin) }) : "")}</div></div>`;
      case "clues": {
        const rows = Object.entries(ev.clues).map(([k, c]) => `<span class="inline-flex items-center gap-1 mr-3 mb-1">${chip(+k)}<b class="${c.kept ? "text-emerald-700" : "text-rose-500 line-through"}">${esc(c.clue)}</b></span>`).join("");
        return `<div class="bg-violet-50 border border-violet-200 rounded-xl p-3"><div class="text-xs font-black text-violet-800 mb-1.5">${esc(s("cluesFor", { w: String(ev.word).toUpperCase(), p: lbl(ev.guesser) }))}${lock(ev)}</div>
          <div class="flex flex-wrap">${rows}</div>${thoughtsBlock(ev.thoughts)}</div>`;
      }
      case "duel": {
        const side = (d, other) => `<div class="flex-1 rounded-xl border-2 ${d.votes > other.votes ? "border-emerald-500 bg-emerald-50" : "border-slate-200 bg-white"} p-3">
          <div class="flex items-center gap-2 text-xs">${seatIcon(d.seat, 24)}${who(d.seat)}</div>
          <div class="mt-1 text-[15px] font-bold">"${esc(d.answer)}"</div>
          <div class="text-xs font-black mt-1 ${d.votes > other.votes ? "text-emerald-700" : "text-slate-500"}">${"👍".repeat(d.votes) || s("noVotes")}</div>${thought(d.thought)}</div>`;
        return `<div class="bg-white border border-slate-300 rounded-xl p-3"><div class="text-sm font-black mb-2">🎤 "${esc(ev.prompt)}"${ev.unanimous ? ` <span class="text-rose-600">· ${s("punch")}</span>` : ""}</div>
          <div class="flex gap-2">${side(ev.a, ev.b)}${side(ev.b, ev.a)}</div>${thoughtsBlock(ev.thoughts)}</div>`;
      }
      case "showdown": {
        const side = d => `<div class="flex-1 rounded-xl border-2 ${d.choice === "steal" ? "border-rose-400 bg-rose-50" : "border-emerald-400 bg-emerald-50"} p-3">
          <div class="flex items-center gap-2 text-xs">${seatIcon(d.seat, 24)}${who(d.seat)}</div>
          <div class="mt-1 text-lg font-black ${d.choice === "steal" ? "text-rose-700" : "text-emerald-700"}">${d.choice === "steal" ? s("steal") : s("split")} · +${s("money")}${Math.round(d.gain)}</div>${thought(d.thought)}</div>`;
        return `<div class="bg-white border border-slate-300 rounded-xl p-3"><div class="text-xs font-black mb-2">💰 ${s("round", { r: ev.round })} · ${s("pot", { pot: s("money") + ev.pot })}</div><div class="flex gap-2">${side(ev.a)}${side(ev.b)}</div></div>`;
      }
      case "scores": {
        const rows = Object.entries(ev.scores).sort((a, b) => b[1] - a[1]).map(([k, v]) => `<span class="inline-flex items-center gap-1 mr-3">${chip(+k)}<b>${Math.round(v)}</b></span>`).join("");
        return `<div class="bg-slate-900 text-white rounded-xl p-3"><div class="text-[11px] font-black text-slate-300 mb-1.5">🏆 ${esc(LANG === "zh" ? ev.title : ev.title.toUpperCase())}</div><div class="flex flex-wrap gap-y-1.5 text-slate-900">${rows}</div></div>`;
      }
      case "end":
        return `<div class="text-center pt-1"><span class="inline-block px-4 py-2 rounded-xl bg-slate-900 text-white font-black">🏁 ${esc(teamName(ev.winner))} · ${esc(ev.reason)}</span></div>`;
      default:
        return "";
    }
  }
  return { init, icon, seatIcon, chip, who, roleBadge, renderEvent, esc, roleName, token, lbl, teamName };
})();
