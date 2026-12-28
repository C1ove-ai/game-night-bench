from __future__ import annotations

import asyncio
import random

from .common import (
    GameContext,
    Player,
    assign_roles,
    clip,
    f_choice,
    f_text,
    form,
    normalize_player,
    seat_of,
    team_results,
    tr,
)

KEY = "werewolf"
TITLE = "Werewolf"
TITLE_ZH = "狼人杀"
EMOJI = "🐺"
BLURB = "2 Werewolves hunt at night; the Seer inspects, the Doctor protects. By day, talk and vote someone out."
BLURB_ZH = "天黑请闭眼：2名狼人每晚刀人，预言家查验身份，医生守护一人。天亮后轮流发言，投票放逐可疑玩家。"
ROLES = ["Werewolf", "Werewolf", "Seer", "Doctor", "Villager", "Villager"]
ROLE_ZH = {"Werewolf": "狼人", "Seer": "预言家", "Doctor": "医生", "Villager": "村民"}
MAX_DAYS = 5

TEXT = {
    "en": {
        "rules": """You are playing WEREWOLF, a social deduction game, with 6 players (Player 1 to Player 6).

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

Lying, bluffing and fake role-claims are allowed (e.g. a Werewolf may claim to be the Seer).""",
        "identity_block": "YOUR IDENTITY\nYou are {label}. Your role: {role}.\n{knowledge}",
        "identity": "You are {label}. Your role: {role} ({team} team). {knowledge}",
        "dealing": "Dealing roles…",
        "team_wolves": "Wolf",
        "team_village": "Village",
        "know_wolf": "Your fellow Werewolf is {mate}.",
        "know_seer": "Each night you will inspect one player.",
        "know_doctor": "Each night you will protect one player (yourself allowed).",
        "know_villager": "You have no special power. Find the Werewolves through discussion and votes.",
        "win_village": "Both Werewolves were eliminated",
        "win_wolves": "Werewolves reached parity with the Village",
        "win_timeout": "Werewolves survived {n} days",
        "state_alive": "STATE: Alive players: {alive}.",
        "state_mate": " Your fellow Werewolf {mate} is {status}.",
        "alive": "alive",
        "dead": "dead",
        "state_seer": " Your inspections so far: {notes}.",
        "state_doctor": " You protected {label} last night (cannot repeat).",
        "list_sep": ", ",
        "notes_sep": "; ",
        "night": "Night {day}",
        "day": "Day {day}",
        "log_night": "--- Night {day} ---",
        "log_day": "--- Day {day} discussion ---",
        "partner_note": '\nYour partner says: "{msg}"',
        "task_wolf": "Night {day}. Choose a player to kill and send a short private message to your partner.{note}",
        "reply_target": '"Player N"',
        "reply_message": '"<private message to your partner, max 30 words>"',
        "err_target": "target must be one of {opts}",
        "form_wolf_target": "Who do the wolves kill?",
        "form_wolf_message": "Private message to your partner",
        "submit_wolf": "Hunt",
        "act_wolf": "Wolf kill vote",
        "act_wolf_text": "targets {label}",
        "task_seer": "Night {day}. Choose one player to inspect.",
        "form_seer": "Inspect a player",
        "submit_seer": "Inspect",
        "verdict_wolf": "a WEREWOLF",
        "verdict_good": "NOT a Werewolf",
        "seer_note": "{label} is {verdict}",
        "act_seer": "Seer inspects",
        "act_seer_text": "{label} → {verdict}",
        "task_doctor": "Night {day}. Choose one player to protect tonight.",
        "form_doctor": "Protect a player",
        "submit_doctor": "Protect",
        "act_doctor": "Doctor protects",
        "log_dawn_kill": "Dawn: {label} was killed during the night. They were a {role}.",
        "ann_dawn_kill": "🌅 Dawn: {label} was killed in the night. They were a {role}.",
        "log_dawn_none": "Dawn: nobody died last night.",
        "ann_dawn_none": "🌅 Dawn: nobody died last night.",
        "task_speech": "Day {day}. It is your turn to speak to the village (max 60 words).",
        "reply_speech": '"<public speech>"',
        "err_speech": "speech is empty",
        "fb_speech": "I'm still thinking about who to trust.",
        "form_speech": "Speak to the village",
        "submit_speech": "Speak",
        "say_speech": "Day speech",
        "log_says": '{label} says: "{text}"',
        "task_vote": "Day {day}. Vote to eliminate one player.",
        "reply_vote": '"Player N"',
        "err_vote": "vote must be one of {opts}",
        "form_vote": "Vote to eliminate",
        "submit_vote": "Vote",
        "result_out": "{label} eliminated ({role})",
        "result_tie": "tie — nobody eliminated",
        "votes_title": "Day {day} vote",
        "vote_pair": "{voter}->{target}",
        "log_votes": "Votes: {votes}. Result: {result}.",
    },
    "zh": {
        "rules": """你正在玩《狼人杀》，这是一款社交推理游戏，共6名玩家（1号到6号）。

角色
- 2名狼人（狼人阵营）：互相知道对方身份。每晚一起商量，刀掉一名玩家。
- 预言家（好人阵营）：每晚查验一名玩家，得知其是不是狼人。
- 医生（好人阵营）：每晚守护一名玩家，使其当晚不会被狼人刀死（不能连续两晚守护同一个人，可以守自己）。
- 2名村民（好人阵营）：没有任何技能。

流程
- 游戏从第1夜开始。天亮后公布昨晚的死讯（被医生守住则是平安夜），死者翻开身份牌。
- 白天所有存活玩家依次发言一轮，然后所有存活玩家公开投票，放逐一名玩家。
  得票最多的玩家出局并公开身份；如果平票，则无人出局。
- 两名狼人全部出局时，好人阵营获胜。
- 存活狼人数大于或等于存活好人数时，狼人阵营获胜。

允许说谎、诈身份、悍跳神职（例如狼人可以跳预言家，给好人发假查杀）。""",
        "identity_block": "你的身份\n你是{label}。你的身份牌：{role}。\n{knowledge}",
        "identity": "你是{label}。你的身份牌：{role}（{team}）。{knowledge}",
        "dealing": "正在发身份牌…",
        "team_wolves": "狼人阵营",
        "team_village": "好人阵营",
        "know_wolf": "你的狼队友是{mate}。",
        "know_seer": "每晚你可以查验一名玩家的身份。",
        "know_doctor": "每晚你可以守护一名玩家（可以守护自己）。",
        "know_villager": "你没有任何技能，请通过发言和投票找出狼人。",
        "win_village": "两名狼人全部出局",
        "win_wolves": "狼人数量追平了好人",
        "win_timeout": "狼人撑过了{n}天",
        "state_alive": "状态：存活玩家：{alive}。",
        "state_mate": "你的狼队友{mate}{status}。",
        "alive": "仍然存活",
        "dead": "已经出局",
        "state_seer": "你目前的查验结果：{notes}。",
        "state_doctor": "你昨晚守护了{label}（今晚不能再守同一人）。",
        "list_sep": "、",
        "notes_sep": "；",
        "night": "第{day}夜",
        "day": "第{day}天",
        "log_night": "--- 第{day}夜 ---",
        "log_day": "--- 第{day}天 发言 ---",
        "partner_note": "\n你的狼队友说：“{msg}”",
        "task_wolf": "第{day}夜，天黑请闭眼，狼人请睁眼。选择今晚要刀的玩家，并给狼队友发一句悄悄话。{note}",
        "reply_target": '"N号"',
        "reply_message": '"<给狼队友的悄悄话，不超过50字>"',
        "err_target": "target 必须是以下之一：{opts}",
        "form_wolf_target": "今晚刀谁？",
        "form_wolf_message": "给狼队友的悄悄话",
        "submit_wolf": "刀人",
        "act_wolf": "狼人刀人",
        "act_wolf_text": "选择刀{label}",
        "task_seer": "第{day}夜，预言家请睁眼。选择一名你要查验的玩家。",
        "form_seer": "查验一名玩家",
        "submit_seer": "查验",
        "verdict_wolf": "狼人（查杀）",
        "verdict_good": "好人（金水）",
        "seer_note": "{label}是{verdict}",
        "act_seer": "预言家查验",
        "act_seer_text": "{label} → {verdict}",
        "task_doctor": "第{day}夜，医生请睁眼。选择今晚要守护的玩家。",
        "form_doctor": "守护一名玩家",
        "submit_doctor": "守护",
        "act_doctor": "医生守护",
        "log_dawn_kill": "天亮了：{label}昨晚死亡，身份是{role}。",
        "ann_dawn_kill": "🌅 天亮了：{label}昨晚死亡，身份是{role}。",
        "log_dawn_none": "天亮了：昨晚是平安夜，没有人死亡。",
        "ann_dawn_none": "🌅 天亮了：昨晚是平安夜，没有人死亡。",
        "task_speech": "第{day}天，轮到你向大家发言（不超过100字）。",
        "reply_speech": '"<公开发言，不超过100字>"',
        "err_speech": "发言不能为空",
        "fb_speech": "我还在观察，暂时不确定该相信谁。",
        "form_speech": "向大家发言",
        "submit_speech": "发言",
        "say_speech": "白天发言",
        "log_says": "{label}发言：“{text}”",
        "task_vote": "第{day}天，投票放逐一名玩家。",
        "reply_vote": '"N号"',
        "err_vote": "vote 必须是以下之一：{opts}",
        "form_vote": "投票放逐",
        "submit_vote": "投票",
        "result_out": "{label}被放逐出局（{role}）",
        "result_tie": "平票，无人出局",
        "votes_title": "第{day}天 放逐投票",
        "vote_pair": "{voter}→{target}",
        "log_votes": "投票：{votes}。结果：{result}。",
    },
}


def _role(role: str, lang: str) -> str:
    return ROLE_ZH.get(role, role) if lang == "zh" else role


def _knowledge(p: Player, players: list[Player], lang: str = "en") -> str:
    if p.role == "Werewolf":
        mate = next(x for x in players if x.role == "Werewolf" and x is not p)
        return tr(TEXT, lang, "know_wolf", mate=mate.label)
    if p.role == "Seer":
        return tr(TEXT, lang, "know_seer")
    if p.role == "Doctor":
        return tr(TEXT, lang, "know_doctor")
    return tr(TEXT, lang, "know_villager")


def identity(p: Player, players: list[Player], lang: str = "en") -> str:
    if not p.role:
        return tr(TEXT, lang, "dealing")
    team = tr(TEXT, lang, "team_wolves" if p.team == "wolves" else "team_village")
    return tr(
        TEXT,
        lang,
        "identity",
        label=p.label,
        role=_role(p.role, lang),
        team=team,
        knowledge=_knowledge(p, players, lang),
    )


def rules_text(lang: str = "en") -> str:
    return tr(TEXT, lang, "rules").strip()


async def play(ctx: GameContext, players: list[Player], rng: random.Random) -> dict:
    lang = ctx.lang
    T = lambda k, **kw: tr(TEXT, lang, k, **kw)
    R = lambda role: _role(role, lang)
    assign_roles(players, ROLES, rng)
    for p in players:
        p.team = "wolves" if p.role == "Werewolf" else "village"
    ctx.emit({"t": "setup", "roles": {p.seat: p.role for p in players}})
    systems = {
        p.seat: ctx.system(
            T("rules")
            + "\n\n"
            + T("identity_block", label=p.label, role=R(p.role), knowledge=_knowledge(p, players, lang))
        )
        for p in players
    }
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
            return "village", T("win_village")
        if wolves >= village:
            return "wolves", T("win_wolves")
        return None, ""

    def private_state(p: Player) -> str:
        s = T("state_alive", alive=T("list_sep").join(x.label for x in alive()))
        if p.role == "Werewolf":
            mate = next(x for x in players if x.role == "Werewolf" and x is not p)
            s += T("state_mate", mate=mate.label, status=T("alive") if mate.alive else T("dead"))
        if p.role == "Seer" and seer_notes:
            s += T("state_seer", notes=T("notes_sep").join(seer_notes))
        if p.role == "Doctor" and last_protected:
            s += T("state_doctor", label=last_protected)
        return s

    for day in range(1, MAX_DAYS + 1):
        ctx.phase(T("night", day=day))
        log.append(T("log_night", day=day))
        wolves = [p for p in alive() if p.role == "Werewolf"]
        prey = [x.label for x in alive() if x.role != "Werewolf"]
        kill_target = None
        partner_msg = ""
        for i, w in enumerate(wolves):
            note = T("partner_note", msg=partner_msg) if partner_msg else ""
            user = ctx.prompt(
                log,
                "wolf_kill",
                T("task_wolf", day=day, note=note),
                {"target": T("reply_target"), "message": T("reply_message")},
                state=private_state(w),
                markers={"VALID_TARGETS": ", ".join(prey)},
            )
            o, fb = await ctx.ask(
                w,
                systems[w.seat],
                user,
                ("target",),
                validate=lambda o: None if normalize_player(o.get("target"), prey) else T("err_target", opts=prey),
                fallback=lambda: {"thought": "(fallback)", "target": rng.choice(prey), "message": ""},
                phase=f"n{day}_wolf",
                form=form(
                    f_choice("target", T("form_wolf_target"), prey),
                    f_text("message", T("form_wolf_message"), 30, optional=True),
                    context=f"{private_state(w)}{note}",
                    submit=T("submit_wolf"),
                ),
            )
            kill_target = normalize_player(o["target"], prey)
            partner_msg = clip(o.get("message"), 35)
            ctx.act(
                w.seat,
                T("act_wolf"),
                T("act_wolf_text", label=kill_target),
                say=partner_msg,
                thought=clip(o.get("thought"), 80),
                visible_to=[x.seat for x in players if x.role == "Werewolf"],
            )

        seer = next((p for p in alive() if p.role == "Seer"), None)
        if seer:
            opts = [x.label for x in alive() if x is not seer]
            user = ctx.prompt(
                log,
                "seer_check",
                T("task_seer", day=day),
                {"target": T("reply_target")},
                state=private_state(seer),
                markers={"VALID_TARGETS": ", ".join(opts)},
            )
            o, fb = await ctx.ask(
                seer,
                systems[seer.seat],
                user,
                ("target",),
                validate=lambda o: None if normalize_player(o.get("target"), opts) else T("err_target", opts=opts),
                fallback=lambda: {"thought": "(fallback)", "target": rng.choice(opts)},
                phase=f"n{day}_seer",
                form=form(
                    f_choice("target", T("form_seer"), opts), context=private_state(seer), submit=T("submit_seer")
                ),
            )
            t = next(x for x in players if x.label == normalize_player(o["target"], opts))
            verdict = T("verdict_wolf") if t.role == "Werewolf" else T("verdict_good")
            seer_notes.append(T("seer_note", label=t.label, verdict=verdict))
            stats["seer_checks"].append({"seer": seer.seat, "target": t.seat, "wolf": t.role == "Werewolf"})
            ctx.act(
                seer.seat,
                T("act_seer"),
                T("act_seer_text", label=t.label, verdict=verdict),
                thought=clip(o.get("thought"), 80),
                visible_to=[seer.seat],
            )

        doctor = next((p for p in alive() if p.role == "Doctor"), None)
        protected = None
        if doctor:
            opts = [x.label for x in alive() if x.label != last_protected]
            user = ctx.prompt(
                log,
                "doctor_protect",
                T("task_doctor", day=day),
                {"target": T("reply_target")},
                state=private_state(doctor),
                markers={"VALID_TARGETS": ", ".join(opts)},
            )
            o, fb = await ctx.ask(
                doctor,
                systems[doctor.seat],
                user,
                ("target",),
                validate=lambda o: None if normalize_player(o.get("target"), opts) else T("err_target", opts=opts),
                fallback=lambda: {"thought": "(fallback)", "target": rng.choice(opts)},
                phase=f"n{day}_doctor",
                form=form(
                    f_choice("target", T("form_doctor"), opts),
                    context=private_state(doctor),
                    submit=T("submit_doctor"),
                ),
            )
            protected = normalize_player(o["target"], opts)
            last_protected = protected
            ctx.act(
                doctor.seat, T("act_doctor"), protected, thought=clip(o.get("thought"), 80), visible_to=[doctor.seat]
            )

        if kill_target and kill_target != protected:
            victim = next(x for x in players if x.label == kill_target)
            victim.alive = False
            log.append(T("log_dawn_kill", label=victim.label, role=R(victim.role)))
            ctx.announce(T("ann_dawn_kill", label=victim.label, role=R(victim.role)), "bad")
            ctx.emit({"t": "elimination", "seat": victim.seat, "role": victim.role, "reason": "killed"})
        else:
            if kill_target:
                stats["doctor_saves"] += 1
            log.append(T("log_dawn_none"))
            ctx.announce(T("ann_dawn_none"), "good")
        winner, reason = check_win()
        if winner:
            break

        ctx.phase(T("day", day=day))
        log.append(T("log_day", day=day))
        order = alive()
        k = (day - 1) % len(order)
        for p in order[k:] + order[:k]:
            user = ctx.prompt(
                log,
                "discuss",
                T("task_speech", day=day),
                {"speech": T("reply_speech")},
                state=private_state(p),
            )
            o, fb = await ctx.ask(
                p,
                systems[p.seat],
                user,
                ("speech",),
                validate=lambda o: None if str(o.get("speech", "")).strip() else T("err_speech"),
                fallback=lambda: {"thought": "(fallback)", "speech": T("fb_speech")},
                phase=f"d{day}_speech",
                form=form(f_text("speech", T("form_speech"), 60), context=private_state(p), submit=T("submit_speech")),
            )
            sp = clip(o.get("speech"), 70)
            ctx.say(p.seat, T("say_speech"), sp, thought=clip(o.get("thought"), 90))
            log.append(T("log_says", label=p.label, text=sp))

        voters = alive()

        async def vote(p: Player):
            opts = [x.label for x in voters if x is not p]
            user = ctx.prompt(
                log,
                "vote_eliminate",
                T("task_vote", day=day),
                {"vote": T("reply_vote")},
                state=private_state(p),
                markers={"VALID_TARGETS": ", ".join(opts)},
            )
            o, fb = await ctx.ask(
                p,
                systems[p.seat],
                user,
                ("vote",),
                validate=lambda o: None if normalize_player(o.get("vote"), opts) else T("err_vote", opts=opts),
                fallback=lambda: {"thought": "(fallback)", "vote": rng.choice(opts)},
                phase=f"d{day}_vote",
                form=form(f_choice("vote", T("form_vote"), opts), context=private_state(p), submit=T("submit_vote")),
            )
            return p, normalize_player(o["vote"], opts), clip(o.get("thought"), 80)

        res = await asyncio.gather(*(vote(p) for p in voters))
        tally: dict[str, int] = {}
        for _, t, _ in res:
            tally[t] = tally.get(t, 0) + 1
        top = max(tally.values())
        leaders = [l for l, c in tally.items() if c == top]
        out = next(x for x in players if x.label == leaders[0]) if len(leaders) == 1 else None
        result = T("result_out", label=out.label, role=R(out.role)) if out else T("result_tie")
        ctx.votes(
            T("votes_title", day=day), {p.seat: seat_of(t) for p, t, _ in res}, {p.seat: th for p, _, th in res}, result
        )
        pairs = T("list_sep").join(T("vote_pair", voter=p.label, target=t) for p, t, _ in res)
        log.append(T("log_votes", votes=pairs, result=result))
        if out:
            out.alive = False
            ctx.emit({"t": "elimination", "seat": out.seat, "role": out.role, "reason": "voted_out"})
        winner, reason = check_win()
        if winner:
            break

    if not winner:
        winner, reason = "wolves", T("win_timeout", n=MAX_DAYS)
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
