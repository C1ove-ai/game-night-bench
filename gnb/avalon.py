from __future__ import annotations

import asyncio
import random

from .common import (
    GameContext,
    Player,
    clip,
    f_choice,
    f_multi,
    f_text,
    form,
    normalize_player,
    player_label,
    seat_of,
    team_results,
    tr,
)

KEY = "avalon"
TITLE = "The Resistance: Avalon"
TITLE_ZH = "阿瓦隆"
EMOJI = "⚔️"
BLURB = "Hidden roles: Merlin, Percival, Morgana, Assassin. Propose teams, vote, sabotage quests."
BLURB_ZH = "隐藏身份：梅林、派西维尔、莫甘娜、刺客。提名组队、投票表决、暗中破坏任务。"

TABLE_SIZE = 6
ROLES = ["Merlin", "Percival", "Loyal Servant", "Loyal Servant", "Morgana", "Assassin"]
ROLE_ZH = {"Merlin": "梅林", "Percival": "派西维尔", "Loyal Servant": "忠臣", "Morgana": "莫甘娜", "Assassin": "刺客"}
EVIL_ROLES = {"Morgana", "Assassin"}
QUEST_SIZES = [2, 3, 4, 3, 4]
MAX_REJECTS = 5

TEXT = {
    "en": {
        "rules": """You are playing "The Resistance: Avalon", a hidden-role social deduction game, with 6 players (Player 1 to Player 6).

TEAMS
- Good (4 players): Merlin, Percival, and 2 Loyal Servants of Arthur.
- Evil (2 players): Morgana and the Assassin.

SECRET KNOWLEDGE
- Merlin knows exactly who the Evil players are.
- Percival sees two players who are Merlin and Morgana, but does not know which is which.
- Evil players know each other.
- Loyal Servants know nothing.

HOW A QUEST WORKS
- There are up to 5 quests. Team sizes: Quest 1 = 2, Quest 2 = 3, Quest 3 = 4, Quest 4 = 3, Quest 5 = 4.
- The Leader proposes a team, then every other player speaks once, then ALL 6 players vote approve/reject publicly.
- 4 or more approvals: the team goes on the quest. Otherwise leadership passes to the next player.
- If 5 proposals in a row are rejected for the same quest, Evil wins immediately.
- On a quest, each team member secretly plays Success or Fail. Good players always play Success. Evil players may play either.
- A single Fail card makes the quest fail. Only the NUMBER of Fail cards is revealed, never who played them.

WINNING
- Evil wins if 3 quests fail.
- If 3 quests succeed, the Assassin gets one guess at who Merlin is. A correct guess steals the win for Evil; otherwise Good wins.
- So Merlin must guide Good without revealing themselves, and Evil must find Merlin.

Bluffing, lying, accusing and claiming roles are all allowed.""",
        "identity_block": "YOUR IDENTITY\nYou are {label}. Your role: {role} ({team_name}).\n{knowledge}",
        "team_good": "Good",
        "team_evil": "Evil",
        "identity": "You are {label}. Your role: {role} ({team}). ",
        "dealing": "Dealing roles…",
        "k_merlin": "You know the Evil players are: {evil}. Never make it obvious that you know.",
        "k_percival": ("One of {a} and {b} is Merlin and the other is Morgana; " "you do not know which is which."),
        "k_evil": "Your Evil teammate is {mate} ({role}).{extra}",
        "k_morgana": " You appear as a possible Merlin to Percival.",
        "k_assassin": " If Good completes 3 quests, YOU make the final guess at who Merlin is.",
        "k_loyal": "You have no secret information. Deduce who is Evil from votes, speeches and quest results.",
        "status": (
            "CURRENT STATE: Quest {q} (team size {size}). "
            "Results so far: {score} (Good {good} / Evil {evil}). "
            "Rejected proposals this quest: {rejects}/{allowed} allowed. Leader: {leader}."
        ),
        "score_s": "S",
        "score_f": "F",
        "score_none": "none yet",
        "phase_quest": "Quest {q} (team of {size})",
        "task_propose": (
            "You are the Leader. Propose a team of exactly {size} players (you may include yourself) "
            "and give a short public speech (max 60 words) to win approval."
        ),
        "thought80": '"<private reasoning, max 80 words>"',
        "thought60": '"<private reasoning, max 60 words>"',
        "reply_team": '["Player N", ...]',
        "reply_speech": '"<public speech>"',
        "err_team_list": "team must be a JSON list of player labels",
        "err_team_size": "team must contain exactly {size} distinct valid players from {labels}",
        "fallback_propose": "Let's try this team.",
        "form_pick": "Pick exactly {size} players",
        "form_pitch": "Pitch your team",
        "submit_propose": "Propose team",
        "log_propose": '[Quest {q}, proposal {n}] Leader {leader} proposes team {team}. {leader} says: "{speech}"',
        "task_discuss": ("Proposed team: {team}. It is your turn to speak publicly " "(max 60 words) before the vote."),
        "err_speech": "speech is empty",
        "fallback_discuss": "No strong opinion on this team.",
        "form_speak": "Say something to the table",
        "submit_speak": "Speak",
        "log_says": '{label} says: "{speech}"',
        "warn_last": " WARNING: this is the 5th proposal; if it is rejected, Evil wins immediately.",
        "task_vote": "Vote on the proposed team: {team}.{warn}",
        "reply_vote": '"approve" | "reject"',
        "err_vote": "vote must be approve or reject",
        "form_vote": "Your vote",
        "submit_vote": "Vote",
        "vote_approve": "approve",
        "vote_reject": "reject",
        "log_votes": "Votes: {votes} -> {result} ({approvals}/6).",
        "log_vote_item": "{label} {vote}",
        "approved": "APPROVED",
        "rejected": "REJECTED",
        "reason_rejects": "5 proposals rejected in a row",
        "task_quest": (
            "You are on the Quest {q} team ({team}). "
            "Secretly play a card. Only the number of Fail cards will be revealed."
        ),
        "reply_card": '"success" | "fail"',
        "err_card": "card must be success or fail",
        "form_card": "Play a card",
        "submit_card": "Play",
        "log_quest": "QUEST {q} RESULT: {result} ({fails} fail card(s)).",
        "quest_success": "SUCCESS",
        "quest_fail": "FAIL",
        "reason_fails": "3 quests failed",
        "phase_assassination": "Assassination",
        "log_assassination": "Good has completed 3 quests. The Evil team now tries to identify Merlin.",
        "task_suggest": "Good won 3 quests. Privately advise your teammate the Assassin ({assassin}) who Merlin is.",
        "reply_player": '"Player N"',
        "reply_whisper": '"<private message to the Assassin, max 40 words>"',
        "err_suggestion": "suggestion must be one of {candidates}",
        "form_suggest": "Who is Merlin?",
        "form_whisper": "Private message to the Assassin",
        "submit_whisper": "Whisper",
        "private_msg": 'Private message from your teammate {mate}: they think Merlin is {advice}. "{msg}"',
        "task_assassinate": "Make your one guess at who Merlin is. If correct, Evil wins.",
        "reply_declaration": '"<public declaration, max 30 words>"',
        "err_target": "target must be one of {candidates}",
        "form_strike": "Strike who you believe is Merlin",
        "form_declaration": "Your declaration",
        "submit_strike": "🗡️ Strike",
        "reason_hit": "Assassin found Merlin",
        "reason_miss": "3 quests succeeded and Merlin stayed hidden",
        "sep": ", ",
    },
    "zh": {
        "rules": """你正在玩「阿瓦隆」，一款隐藏身份的社交推理游戏，共6名玩家（1号到6号）。

阵营
- 好人（4人）：梅林、派西维尔，以及2名亚瑟的忠臣。
- 坏人（2人）：莫甘娜和刺客。

秘密信息
- 梅林确切知道谁是坏人。
- 派西维尔能看到两名玩家，其中一个是梅林、一个是莫甘娜，但分不清谁是谁。
- 坏人互相认识。
- 忠臣什么都不知道。

任务流程
- 最多进行5次任务。每次任务的人数：第1次2人，第2次3人，第3次4人，第4次3人，第5次4人。
- 队长先提名一支队伍，其余玩家依次发言一次，然后全部6名玩家公开投票：赞成（approve）或反对（reject）。
- 4票及以上赞成，队伍出发执行任务；否则由下一位玩家接任队长重新提名。
- 同一次任务如果连续5次提名都被否决，坏人直接获胜。
- 执行任务时，每名队员秘密打出一张成功（success）或失败（fail）牌。好人只能出成功；坏人可以任选。
- 只要出现一张失败牌，任务就失败。只公布失败牌的数量，不公布是谁出的。

胜负条件
- 3次任务失败，坏人获胜。
- 如果3次任务成功，刺客有一次机会指认谁是梅林。刺中则坏人翻盘获胜，否则好人获胜。
- 所以梅林要在不暴露自己的前提下带领好人，坏人则要想办法找出梅林。

允许虚张声势、撒谎、指控别人，也可以跳身份（声称自己是某个角色）。""",
        "identity_block": "你的身份\n你是{label}。你的角色：{role}（{team_name}）。\n{knowledge}",
        "team_good": "好人阵营",
        "team_evil": "坏人阵营",
        "identity": "你是{label}。你的角色：{role}（{team}）。",
        "dealing": "正在发身份牌…",
        "k_merlin": "你知道坏人是：{evil}。千万不要让别人看出你知道。",
        "k_percival": "{a}和{b}之中，一个是梅林，另一个是莫甘娜；你不知道谁是谁。",
        "k_evil": "你的坏人队友是{mate}（{role}）。{extra}",
        "k_morgana": "在派西维尔眼中，你也可能是梅林。",
        "k_assassin": "如果好人完成了3次任务，将由你来最终指认谁是梅林。",
        "k_loyal": "你没有任何秘密信息。请通过投票、发言和任务结果推断谁是坏人。",
        "status": (
            "当前状态：第{q}次任务（{size}人）。"
            "目前战绩：{score}（好人{good}胜 / 坏人{evil}胜）。"
            "本次任务已否决提名：{rejects}次（最多可否决{allowed}次）。队长：{leader}。"
        ),
        "score_s": "成功",
        "score_f": "失败",
        "score_none": "暂无",
        "phase_quest": "第{q}次任务（{size}人）",
        "task_propose": (
            "你是本轮队长。请提名一支恰好{size}人的队伍（可以包括你自己），"
            "并做一段简短的公开发言（不超过100字）争取大家投赞成票。"
        ),
        "thought80": '"<私密思考，不超过120字>"',
        "thought60": '"<私密思考，不超过100字>"',
        "reply_team": '["N号", ...]',
        "reply_speech": '"<公开发言>"',
        "err_team_list": "team 必须是由玩家编号组成的 JSON 列表",
        "err_team_size": "team 必须恰好包含{size}名不同的有效玩家，可选：{labels}",
        "fallback_propose": "就试试这支队伍吧。",
        "form_pick": "选择恰好{size}名玩家",
        "form_pitch": "为你的队伍拉票",
        "submit_propose": "提名队伍",
        "log_propose": "【第{q}次任务·第{n}次提名】队长{leader}提名队伍：{team}。{leader}说：「{speech}」",
        "task_discuss": "提名的队伍：{team}。投票前轮到你公开发言（不超过100字）。",
        "err_speech": "speech 不能为空",
        "fallback_discuss": "这支队伍我暂时没有太强烈的看法。",
        "form_speak": "对大家说点什么",
        "submit_speak": "发言",
        "log_says": "{label}说：「{speech}」",
        "warn_last": "注意：这已经是第5次提名，如果再被否决，坏人将直接获胜。",
        "task_vote": "请对提名的队伍投票：{team}。赞成填 approve，反对填 reject。{warn}",
        "reply_vote": '"approve" 或 "reject"',
        "err_vote": "vote 只能是 approve 或 reject",
        "form_vote": "你的投票",
        "submit_vote": "投票",
        "vote_approve": "赞成",
        "vote_reject": "反对",
        "log_votes": "投票：{votes} → {result}（{approvals}/6票赞成）。",
        "log_vote_item": "{label}{vote}",
        "approved": "通过",
        "rejected": "否决",
        "reason_rejects": "连续5次提名被否决",
        "task_quest": (
            "你在第{q}次任务的队伍中（{team}）。请秘密打出一张牌：成功填 success，失败填 fail。"
            "只会公布失败牌的数量。"
        ),
        "reply_card": '"success" 或 "fail"',
        "err_card": "card 只能是 success 或 fail",
        "form_card": "出一张牌",
        "submit_card": "打出",
        "log_quest": "第{q}次任务结果：{result}（{fails}张失败牌）。",
        "quest_success": "成功",
        "quest_fail": "失败",
        "reason_fails": "3次任务失败",
        "phase_assassination": "刺杀梅林",
        "log_assassination": "好人已完成3次任务。坏人现在要设法找出梅林。",
        "task_suggest": "好人赢下了3次任务。请私下告诉你的队友刺客（{assassin}），你认为谁是梅林。",
        "reply_player": '"N号"',
        "reply_whisper": '"<给刺客的私信，不超过60字>"',
        "err_suggestion": "suggestion 必须是以下之一：{candidates}",
        "form_suggest": "谁是梅林？",
        "form_whisper": "给刺客的私信",
        "submit_whisper": "悄悄说",
        "private_msg": "私信：你的队友{mate}认为梅林是{advice}。「{msg}」",
        "task_assassinate": "你只有一次机会指认谁是梅林。猜中则坏人获胜。",
        "reply_declaration": '"<公开宣言，不超过50字>"',
        "err_target": "target 必须是以下之一：{candidates}",
        "form_strike": "刺杀你认为是梅林的人",
        "form_declaration": "你的宣言",
        "submit_strike": "🗡️ 刺杀",
        "reason_hit": "刺客找到了梅林",
        "reason_miss": "3次任务成功，梅林成功隐藏",
        "sep": "、",
    },
}


def role_name(role: str, lang: str = "en") -> str:
    return ROLE_ZH.get(role, role) if lang == "zh" else role


def _knowledge(p: Player, players: list[Player], lang: str = "en") -> str:
    T = lambda k, **kw: tr(TEXT, lang, k, **kw)
    lbl = lambda x: player_label(x.seat, lang)
    evil = [lbl(x) for x in players if x.role in EVIL_ROLES]
    if p.role == "Merlin":
        return T("k_merlin", evil=T("sep").join(evil))
    if p.role == "Percival":
        pair = sorted([x for x in players if x.role in ("Merlin", "Morgana")], key=lambda x: x.seat)
        return T("k_percival", a=lbl(pair[0]), b=lbl(pair[1]))
    if p.role in EVIL_ROLES:
        mate = next(x for x in players if x.role in EVIL_ROLES and x is not p)
        extra = T("k_morgana") if p.role == "Morgana" else T("k_assassin")
        return T("k_evil", mate=lbl(mate), role=role_name(mate.role, lang), extra=extra)
    return T("k_loyal")


def _status(quest_results: list[bool], quest_idx: int, rejects: int, leader: Player, lang: str = "en") -> str:
    T = lambda k, **kw: tr(TEXT, lang, k, **kw)
    score = " ".join(T("score_s") if r else T("score_f") for r in quest_results) or T("score_none")
    return T(
        "status",
        q=quest_idx + 1,
        size=QUEST_SIZES[quest_idx],
        score=score,
        good=sum(quest_results),
        evil=len(quest_results) - sum(quest_results),
        rejects=rejects,
        allowed=MAX_REJECTS - 1,
        leader=player_label(leader.seat, lang),
    )


async def play(ctx: GameContext, players: list[Player], rng: random.Random) -> dict:
    T = lambda k, **kw: tr(TEXT, ctx.lang, k, **kw)
    if not all(p.role for p in players):
        roles = ROLES[:]
        rng.shuffle(roles)
        for p, r in zip(players, roles):
            p.role = r
    for p in players:
        p.team = "evil" if p.role in EVIL_ROLES else "good"

    labels = [p.label for p in players]
    sep = T("sep")
    systems = {
        p.seat: ctx.system(
            T("rules")
            + "\n\n"
            + T(
                "identity_block",
                label=p.label,
                role=role_name(p.role, ctx.lang),
                team_name=T("team_evil") if p.team == "evil" else T("team_good"),
                knowledge=_knowledge(p, players, ctx.lang),
            )
        )
        for p in players
    }
    ctx.emit({"t": "setup", "roles": {p.seat: p.role for p in players}})

    log: list[str] = []
    quest_results: list[bool] = []
    leader_idx = rng.randrange(len(players))
    winner, reason = None, ""
    proposal_no = 0

    for quest_idx in range(5):
        size = QUEST_SIZES[quest_idx]
        rejects = 0
        ctx.emit({"t": "phase", "text": T("phase_quest", q=quest_idx + 1, size=size)})
        while True:
            proposal_no += 1
            leader = players[leader_idx % len(players)]
            leader_idx += 1
            status = _status(quest_results, quest_idx, rejects, leader, ctx.lang)

            user = ctx.prompt(
                log,
                "propose",
                T("task_propose", size=size),
                {"thought": T("thought80"), "team": T("reply_team"), "speech": T("reply_speech")},
                state=status,
                markers={"VALID_TARGETS": ", ".join(labels), "TEAM_SIZE": str(size)},
            )

            def v_team(o, size=size):
                team = o.get("team")
                if not isinstance(team, list):
                    return T("err_team_list")
                norm = [normalize_player(x, labels) for x in team]
                if None in norm or len(set(norm)) != size:
                    return T("err_team_size", size=size, labels=labels)
                return None

            obj, fb = await ctx.ask(
                leader,
                systems[leader.seat],
                user,
                ("team",),
                v_team,
                fallback=lambda size=size: {
                    "thought": "(fallback)",
                    "team": rng.sample(labels, size),
                    "speech": T("fallback_propose"),
                },
                phase=f"q{quest_idx + 1}_propose",
                form=form(
                    f_multi("team", T("form_pick", size=size), labels, count=size),
                    f_text("speech", T("form_pitch"), 60),
                    submit=T("submit_propose"),
                ),
            )
            team = sorted({normalize_player(x, labels) for x in obj["team"]}, key=seat_of)
            team_seats = [seat_of(x) for x in team]
            team_txt = sep.join(team)
            speech = clip(obj.get("speech"), 70)
            ctx.emit(
                {
                    "t": "speech",
                    "kind": "propose",
                    "quest": quest_idx + 1,
                    "proposal": proposal_no,
                    "seat": leader.seat,
                    "team": team_seats,
                    "text": speech,
                    "thought": clip(obj.get("thought"), 90),
                    "fallback": fb,
                }
            )
            log.append(
                T("log_propose", q=quest_idx + 1, n=rejects + 1, leader=leader.label, team=team_txt, speech=speech)
            )

            li = players.index(leader)
            for p in players[li + 1 :] + players[:li]:
                user = ctx.prompt(
                    log,
                    "discuss",
                    T("task_discuss", team=team_txt),
                    {"thought": T("thought80"), "speech": T("reply_speech")},
                    state=status,
                )
                o, fb = await ctx.ask(
                    p,
                    systems[p.seat],
                    user,
                    ("speech",),
                    validate=lambda o: None if str(o.get("speech", "")).strip() else T("err_speech"),
                    fallback=lambda: {"thought": "(fallback)", "speech": T("fallback_discuss")},
                    phase=f"q{quest_idx + 1}_discuss",
                    form=form(f_text("speech", T("form_speak"), 60), submit=T("submit_speak")),
                )
                sp = clip(o.get("speech"), 70)
                ctx.emit(
                    {
                        "t": "speech",
                        "kind": "discuss",
                        "quest": quest_idx + 1,
                        "proposal": proposal_no,
                        "seat": p.seat,
                        "text": sp,
                        "thought": clip(o.get("thought"), 90),
                        "fallback": fb,
                    }
                )
                log.append(T("log_says", label=p.label, speech=sp))

            last_chance = rejects == MAX_REJECTS - 1

            async def team_vote(p: Player):
                warn = T("warn_last") if last_chance else ""
                user = ctx.prompt(
                    log,
                    "team_vote",
                    T("task_vote", team=team_txt, warn=warn),
                    {"thought": T("thought60"), "vote": T("reply_vote")},
                    state=status,
                )
                o, fb = await ctx.ask(
                    p,
                    systems[p.seat],
                    user,
                    ("vote",),
                    validate=lambda o: (
                        None if str(o.get("vote", "")).lower().strip() in ("approve", "reject") else T("err_vote")
                    ),
                    fallback=lambda: {"thought": "(fallback)", "vote": "approve"},
                    phase=f"q{quest_idx + 1}_vote",
                    form=form(f_choice("vote", T("form_vote"), ["approve", "reject"]), submit=T("submit_vote")),
                )
                return p, str(o["vote"]).lower().strip(), clip(o.get("thought"), 80), fb

            results = await asyncio.gather(*(team_vote(p) for p in players))
            votes = {p.seat: v for p, v, _, _ in results}
            approvals = sum(v == "approve" for v in votes.values())
            approved = approvals >= 4
            ctx.emit(
                {
                    "t": "team_vote",
                    "quest": quest_idx + 1,
                    "proposal": proposal_no,
                    "team": team_seats,
                    "votes": votes,
                    "thoughts": {p.seat: th for p, _, th, _ in results},
                    "approved": approved,
                }
            )
            log.append(
                T(
                    "log_votes",
                    votes=sep.join(T("log_vote_item", label=p.label, vote=T("vote_" + votes[p.seat])) for p in players),
                    result=T("approved") if approved else T("rejected"),
                    approvals=approvals,
                )
            )

            if not approved:
                rejects += 1
                if rejects >= MAX_REJECTS:
                    winner, reason = "evil", T("reason_rejects")
                    break
                continue

            members = [p for p in players if p.seat in team_seats]

            async def quest_card(p: Player):
                if p.team == "good":
                    return p, "success", "", False
                user = ctx.prompt(
                    log,
                    "quest",
                    T("task_quest", q=quest_idx + 1, team=team_txt),
                    {"thought": T("thought60"), "card": T("reply_card")},
                    state=status,
                )
                o, fb = await ctx.ask(
                    p,
                    systems[p.seat],
                    user,
                    ("card",),
                    validate=lambda o: (
                        None if str(o.get("card", "")).lower().strip() in ("success", "fail") else T("err_card")
                    ),
                    fallback=lambda: {"thought": "(fallback)", "card": "fail"},
                    phase=f"q{quest_idx + 1}_quest",
                    form=form(f_choice("card", T("form_card"), ["success", "fail"]), submit=T("submit_card")),
                )
                return p, str(o["card"]).lower().strip(), clip(o.get("thought"), 80), fb

            cards = await asyncio.gather(*(quest_card(p) for p in members))
            fails = sum(c == "fail" for _, c, _, _ in cards)
            success = fails == 0
            quest_results.append(success)
            ctx.emit(
                {
                    "t": "quest",
                    "quest": quest_idx + 1,
                    "team": team_seats,
                    "fails": fails,
                    "success": success,
                    "cards": {p.seat: c for p, c, _, _ in cards},
                    "thoughts": {p.seat: th for p, _, th, _ in cards if th},
                }
            )
            log.append(
                T(
                    "log_quest",
                    q=quest_idx + 1,
                    result=T("quest_success") if success else T("quest_fail"),
                    fails=fails,
                )
            )
            break

        if winner:
            break
        if len(quest_results) - sum(quest_results) >= 3:
            winner, reason = "evil", T("reason_fails")
            break
        if sum(quest_results) >= 3:
            break

    merlin = next(p for p in players if p.role == "Merlin")
    assassination = None
    if not winner:
        assassin = next(p for p in players if p.role == "Assassin")
        morgana = next(p for p in players if p.role == "Morgana")
        candidates = [p.label for p in players if p.team == "good"]
        ctx.emit({"t": "phase", "text": T("phase_assassination")})
        log.append(T("log_assassination"))

        user = ctx.prompt(
            log,
            "suggest_merlin",
            T("task_suggest", assassin=assassin.label),
            {"thought": T("thought80"), "suggestion": T("reply_player"), "speech": T("reply_whisper")},
            markers={"VALID_TARGETS": ", ".join(candidates)},
        )
        o, fb = await ctx.ask(
            morgana,
            systems[morgana.seat],
            user,
            ("suggestion",),
            validate=lambda o: (
                None
                if normalize_player(o.get("suggestion"), candidates)
                else T("err_suggestion", candidates=candidates)
            ),
            fallback=lambda: {"thought": "(fallback)", "suggestion": rng.choice(candidates), "speech": ""},
            phase="assassination_advice",
            form=form(
                f_choice("suggestion", T("form_suggest"), candidates),
                f_text("speech", T("form_whisper"), 40),
                submit=T("submit_whisper"),
            ),
        )
        advice = normalize_player(o.get("suggestion"), candidates)
        advice_msg = clip(o.get("speech"), 45)
        ctx.emit(
            {
                "t": "speech",
                "kind": "evil_whisper",
                "seat": morgana.seat,
                "text": advice_msg,
                "thought": clip(o.get("thought"), 90),
                "suggestion": seat_of(advice),
                "fallback": fb,
                "visible_to": [morgana.seat, assassin.seat],
            }
        )

        user = ctx.prompt(
            log,
            "assassinate",
            T("task_assassinate"),
            {"thought": T("thought80"), "target": T("reply_player"), "speech": T("reply_declaration")},
            state=T("private_msg", mate=morgana.label, advice=advice, msg=advice_msg),
            markers={"VALID_TARGETS": ", ".join(candidates)},
        )
        o, fb = await ctx.ask(
            assassin,
            systems[assassin.seat],
            user,
            ("target",),
            validate=lambda o: (
                None if normalize_player(o.get("target"), candidates) else T("err_target", candidates=candidates)
            ),
            fallback=lambda: {"thought": "(fallback)", "target": advice, "speech": ""},
            phase="assassination",
            form=form(
                f_choice("target", T("form_strike"), candidates),
                f_text("speech", T("form_declaration"), 30),
                submit=T("submit_strike"),
            ),
        )
        target = normalize_player(o.get("target"), candidates)
        hit = target == merlin.label
        assassination = {
            "assassin": assassin.seat,
            "target": seat_of(target),
            "hit": hit,
            "advice": seat_of(advice),
        }
        ctx.emit(
            {
                "t": "assassination",
                **assassination,
                "text": clip(o.get("speech"), 35),
                "thought": clip(o.get("thought"), 90),
                "merlin": merlin.seat,
                "fallback": fb,
            }
        )
        winner, reason = ("evil", T("reason_hit")) if hit else ("good", T("reason_miss"))

    ctx.emit({"t": "end", "winner": winner, "reason": reason})
    return {
        "winner": winner,
        "end_reason": reason,
        "quest_results": quest_results,
        "assassination": assassination,
        "player_results": team_results(players, winner),
    }


def identity(p: Player, players: list[Player], lang: str = "en") -> str:
    if not p.role:
        return tr(TEXT, lang, "dealing")
    team = p.team.title() if lang == "en" else tr(TEXT, lang, "team_evil" if p.team == "evil" else "team_good")
    head = tr(TEXT, lang, "identity", label=player_label(p.seat, lang), role=role_name(p.role, lang), team=team)
    return head + _knowledge(p, players, lang)


def rules_text(lang: str = "en") -> str:
    return tr(TEXT, lang, "rules")
