from __future__ import annotations

import asyncio
import random
import re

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

KEY = "spyfall"
TITLE = "Spyfall"
TITLE_ZH = "间谍危机"
EMOJI = "🕶️"
BLURB = "Everyone knows the secret location except the Spy. Ask sharp questions, give answers that prove you know — without tipping off the Spy."
BLURB_ZH = "除了间谍，所有人都知道秘密地点。互相提问、巧妙作答，既要证明自己知情，又不能让间谍猜出地点。"
ROLES = ["Spy"] + ["Agent"] * 5
ROLE_ZH = {"Spy": "间谍", "Agent": "特工"}
N_QUESTIONS = 10

LOCATIONS = {
    "en": [
        "Airplane",
        "Bank",
        "Beach",
        "Casino",
        "Cathedral",
        "Circus",
        "Corporate Party",
        "Day Spa",
        "Embassy",
        "Hospital",
        "Hotel",
        "Military Base",
        "Movie Studio",
        "Cruise Ship",
        "Passenger Train",
        "Pirate Ship",
        "Polar Research Station",
        "Police Station",
        "Restaurant",
        "School",
        "Gas Station",
        "Space Station",
        "Submarine",
        "Supermarket",
        "Theater",
        "University",
        "Zoo",
        "Nightclub",
        "Museum",
        "Ski Resort",
    ],
    "zh": [
        "医院",
        "火锅店",
        "高铁",
        "网吧",
        "寺庙",
        "幼儿园",
        "电影院",
        "健身房",
        "机场",
        "银行",
        "海滩",
        "菜市场",
        "大学宿舍",
        "婚礼现场",
        "公司年会",
        "KTV",
        "洗浴中心",
        "动物园",
        "博物馆",
        "派出所",
        "游乐园",
        "理发店",
        "加油站",
        "超市",
        "图书馆",
        "滑雪场",
        "邮轮",
        "空间站",
        "驾校",
        "夜市",
    ],
}

TEXT = {
    "en": {
        "rules": """You are playing SPYFALL with 6 players (Player 1 to Player 6).

RULES
- 5 players are Agents and all know the same secret LOCATION. 1 player is the Spy and does NOT know the location.
- Possible locations: {locations}.
- Players take turns: the current player asks any other player one question (not the player who just asked them).
  The asked player answers, then becomes the next asker. There will be {n} questions in total.
- Agents: prove you know the location with answers that are specific enough to convince other Agents,
  but vague enough that the Spy cannot work out the location.
- Spy: blend in, bluff your answers, and try to deduce the location from what others say.
- After all questions, everyone votes on who the Spy is. If the most-voted player is the Spy, the Spy gets
  ONE final guess at the location: correct = Spy wins, wrong = Agents win.
  If the Agents accuse the wrong player (or tie), the Spy wins.""",
        "identity_block": "YOUR IDENTITY\nYou are {label}. {secret}",
        "identity": "You are {label}. {secret}",
        "dealing": "Dealing cards…",
        "loc_sep": ", ",
        "secret_spy": "You are the SPY. You do NOT know the location.",
        "secret_agent": 'You are an Agent. The secret location is: "{loc}".',
        "phase_q": "Questioning",
        "phase_accuse": "Accusation",
        "state_q": "STATE: {secret} Question {qi}/{n}.",
        "state": "STATE: {secret}",
        "task_ask": "Question {qi} of {n}: choose a player and ask them one question.",
        "reply_target": '"Player N"',
        "reply_question": '"<your question, max 25 words>"',
        "err_ask": "target must be one of {opts} and question non-empty",
        "fb_question": "What do you like most about being here?",
        "form_target": "Who do you question?",
        "form_question": "Your question",
        "submit_ask": "Ask",
        "say_ask": "Asks {label}",
        "log_ask": '{asker} asks {target}: "{q}"',
        "task_answer": '{asker} asked you: "{q}" Answer it (max 30 words).',
        "reply_answer": '"<your answer>"',
        "err_answer": "answer is empty",
        "fb_answer": "Hard to say, it depends on the day.",
        "form_answer": 'Answer: "{q}"',
        "submit_answer": "Answer",
        "say_answer": "Answers",
        "log_answer": '{label} answers: "{a}"',
        "log_vote_start": "--- Questioning is over. Everyone votes on who the Spy is. ---",
        "task_accuse": "Vote for the player you believe is the Spy",
        "accuse_spy": " (you ARE the Spy: vote to frame someone else).",
        "accuse_agent": ".",
        "reply_vote": '"Player N"',
        "err_vote": "vote must be one of {opts}",
        "form_vote": "Who is the Spy?",
        "submit_vote": "Accuse",
        "votes_title": "Who is the Spy?",
        "result_accused": "{label} accused",
        "result_tie": "tie — nobody accused",
        "vote_pair": "{voter}->{target}",
        "vote_sep": ", ",
        "log_votes": "Votes: {votes}",
        "ann_caught": "🎯 {label} was the SPY! They get one last guess at the location…",
        "log_caught": "{label} has been caught as the Spy and gets one final guess at the location.",
        "state_caught": "STATE: You have been caught. Guess the location to steal the win.",
        "task_guess": "Name the secret location.",
        "reply_location": '"<one of the possible locations>"',
        "reply_last": '"<last words, max 20 words>"',
        "err_location": "location must be from the list",
        "form_guess": "Guess the location",
        "form_last": "Last words",
        "submit_guess": "Guess",
        "act_guess": "Spy's final guess",
        "act_guess_text": '"{guess}" — {verdict} (it was {location})',
        "correct": "CORRECT",
        "wrong": "wrong",
        "win_spy_guess": "Spy was caught but guessed the location",
        "win_agents": "Spy caught and guessed wrong",
        "ann_wrong": "❌ {label} was an innocent Agent. The Spy ({spy}) escapes!",
        "win_wrong": "Agents accused the wrong player",
        "ann_tie": "❌ The vote was tied. The Spy ({spy}) escapes!",
        "win_tie": "Tied accusation vote",
        "ann_location": "📍 The location was: {location}",
    },
    "zh": {
        "rules": """你正在玩《间谍危机》，共6名玩家（1号到6号）。

规则
- 5名玩家是特工，他们都知道同一个秘密地点；1名玩家是间谍，不知道地点在哪里。
- 所有可能的地点：{locations}。
- 玩家轮流提问：当前提问者向任意一名其他玩家提一个问题（不能反问刚刚问过自己的人）。
  被提问的玩家回答后，成为下一个提问者。全场共进行{n}次提问。
- 特工：回答要足够具体，让其他特工相信你知道地点；又要足够含糊，不能让间谍猜出地点。
- 间谍：伪装成特工，随机应变地编造回答，并从别人的问答中推理出地点。
- 提问结束后，所有人投票指认间谍。如果得票最多的人正是间谍，间谍还有一次猜地点的机会：
  猜对则间谍翻盘获胜，猜错则特工获胜。
  如果特工投错了人（或者平票），间谍直接获胜。""",
        "identity_block": "你的身份\n你是{label}。{secret}",
        "identity": "你是{label}。{secret}",
        "dealing": "正在发牌…",
        "loc_sep": "、",
        "secret_spy": "你是间谍，你不知道秘密地点。",
        "secret_agent": "你是特工，秘密地点是：“{loc}”。",
        "phase_q": "提问环节",
        "phase_accuse": "指认间谍",
        "state_q": "状态：{secret}当前是第{qi}/{n}问。",
        "state": "状态：{secret}",
        "task_ask": "第{qi}问（共{n}问）：选择一名玩家，向他提一个问题。",
        "reply_target": '"N号"',
        "reply_question": '"<你的问题，不超过40字>"',
        "err_ask": "target 必须是以下之一：{opts}，且 question 不能为空",
        "fb_question": "你平时来这里，最喜欢做什么？",
        "form_target": "你要问谁？",
        "form_question": "你的问题",
        "submit_ask": "提问",
        "say_ask": "提问{label}",
        "log_ask": "{asker}问{target}：“{q}”",
        "task_answer": "{asker}问你：“{q}” 请回答（不超过50字）。",
        "reply_answer": '"<你的回答，不超过50字>"',
        "err_answer": "回答不能为空",
        "fb_answer": "这个不好说，得看具体情况。",
        "form_answer": "回答：“{q}”",
        "submit_answer": "回答",
        "say_answer": "回答",
        "log_answer": "{label}回答：“{a}”",
        "log_vote_start": "--- 提问结束，所有人投票指认间谍。 ---",
        "task_accuse": "投票选出你认为是间谍的玩家",
        "accuse_spy": "（你就是间谍：把票投给别人，嫁祸于人）。",
        "accuse_agent": "。",
        "reply_vote": '"N号"',
        "err_vote": "vote 必须是以下之一：{opts}",
        "form_vote": "谁是间谍？",
        "submit_vote": "指认",
        "votes_title": "谁是间谍？",
        "result_accused": "{label}被指认为间谍",
        "result_tie": "平票，无人被指认",
        "vote_pair": "{voter}→{target}",
        "vote_sep": "，",
        "log_votes": "投票：{votes}",
        "ann_caught": "🎯 {label}就是间谍！TA还有最后一次猜地点的机会……",
        "log_caught": "{label}被识破是间谍，获得最后一次猜地点的机会。",
        "state_caught": "状态：你已经被识破了。猜中秘密地点就能翻盘获胜。",
        "task_guess": "说出秘密地点。",
        "reply_location": '"<从可能的地点中选一个，用中文原名>"',
        "reply_last": '"<临别感言，不超过30字>"',
        "err_location": "location 必须是地点列表中的一个",
        "form_guess": "猜测地点",
        "form_last": "临别感言",
        "submit_guess": "猜地点",
        "act_guess": "间谍最后的猜测",
        "act_guess_text": "“{guess}”——{verdict}（正确答案是{location}）",
        "correct": "猜对了",
        "wrong": "猜错了",
        "win_spy_guess": "间谍虽被识破，但猜中了地点",
        "win_agents": "间谍被识破且猜错了地点",
        "ann_wrong": "❌ {label}是无辜的特工。间谍（{spy}）成功脱身！",
        "win_wrong": "特工投错了人",
        "ann_tie": "❌ 投票平局。间谍（{spy}）成功脱身！",
        "win_tie": "指认投票平局",
        "ann_location": "📍 秘密地点是：{location}",
    },
}


def _locs(lang: str) -> list[str]:
    return LOCATIONS.get(lang, LOCATIONS["en"])


def _secret(p: Player, lang: str = "en") -> str:
    if p.role == "Spy":
        return tr(TEXT, lang, "secret_spy")
    return tr(TEXT, lang, "secret_agent", loc=p.word)


def _match_location(value, lang: str) -> str | None:
    locs = _locs(lang)
    s = str(value or "").strip()
    low = s.lower()
    exact = next((x for x in locs if x.lower() == low), None)
    if exact or lang != "zh":
        return exact
    s = re.sub(r"[\s\"'“”‘’《》「」。，、！？!?.,]", "", s).lower()
    exact = next((x for x in locs if x.lower() == s), None)
    if exact:
        return exact
    hits = [x for x in locs if x.lower() in s]
    if not hits:
        return None
    best = max(hits, key=len)
    return best if all(h in best for h in hits) else None


def identity(p: Player, players: list[Player], lang: str = "en") -> str:
    if not p.role:
        return tr(TEXT, lang, "dealing")
    return tr(TEXT, lang, "identity", label=p.label, secret=_secret(p, lang))


def rules_text(lang: str = "en") -> str:
    return tr(TEXT, lang, "rules", locations=tr(TEXT, lang, "loc_sep").join(_locs(lang)), n=N_QUESTIONS).strip()


async def play(ctx: GameContext, players: list[Player], rng: random.Random) -> dict:
    lang = ctx.lang
    T = lambda k, **kw: tr(TEXT, lang, k, **kw)
    S = lambda p: _secret(p, lang)
    locs = _locs(lang)
    assign_roles(players, ROLES, rng)
    location = rng.choice(locs)
    for p in players:
        p.team = "spy" if p.role == "Spy" else "agents"
        p.word = "" if p.role == "Spy" else location
    spy = next(p for p in players if p.role == "Spy")
    ctx.emit({"t": "setup", "location": location, "spy": spy.seat})
    rules = rules_text(lang)
    systems = {p.seat: ctx.system(rules + "\n\n" + T("identity_block", label=p.label, secret=S(p))) for p in players}
    labels = [p.label for p in players]
    log: list[str] = []
    ctx.phase(T("phase_q"))
    asker = rng.choice(players)
    last_asker: Player | None = None

    for qi in range(1, N_QUESTIONS + 1):
        opts = [l for l in labels if l != asker.label and (last_asker is None or l != last_asker.label)]
        secret_line = T("state_q", secret=S(asker), qi=qi, n=N_QUESTIONS)
        user = ctx.prompt(
            log,
            "ask_question",
            T("task_ask", qi=qi, n=N_QUESTIONS),
            {"target": T("reply_target"), "question": T("reply_question")},
            state=secret_line,
            markers={"VALID_TARGETS": ", ".join(opts)},
        )
        o, fb = await ctx.ask(
            asker,
            systems[asker.seat],
            user,
            ("target", "question"),
            validate=lambda o: (
                None
                if normalize_player(o.get("target"), opts) and str(o.get("question", "")).strip()
                else T("err_ask", opts=opts)
            ),
            fallback=lambda: {
                "thought": "(fallback)",
                "target": rng.choice(opts),
                "question": T("fb_question"),
            },
            phase=f"q{qi}_ask",
            form=form(
                f_choice("target", T("form_target"), opts),
                f_text("question", T("form_question"), 25),
                context=secret_line,
                submit=T("submit_ask"),
            ),
        )
        target = next(p for p in players if p.label == normalize_player(o["target"], opts))
        q = clip(o["question"], 30)
        ctx.say(asker.seat, T("say_ask", label=target.label), q, thought=clip(o.get("thought"), 80), to=target.seat)
        log.append(T("log_ask", asker=asker.label, target=target.label, q=q))

        secret_line = T("state", secret=S(target))
        user = ctx.prompt(
            log,
            "answer",
            T("task_answer", asker=asker.label, q=q),
            {"answer": T("reply_answer")},
            state=secret_line,
        )
        o, fb = await ctx.ask(
            target,
            systems[target.seat],
            user,
            ("answer",),
            validate=lambda o: None if str(o.get("answer", "")).strip() else T("err_answer"),
            fallback=lambda: {"thought": "(fallback)", "answer": T("fb_answer")},
            phase=f"q{qi}_answer",
            form=form(f_text("answer", T("form_answer", q=q), 30), context=secret_line, submit=T("submit_answer")),
        )
        a = clip(o["answer"], 35)
        ctx.say(target.seat, T("say_answer"), a, thought=clip(o.get("thought"), 80))
        log.append(T("log_answer", label=target.label, a=a))
        last_asker, asker = asker, target

    ctx.phase(T("phase_accuse"))
    log.append(T("log_vote_start"))

    async def vote(p: Player):
        opts = [l for l in labels if l != p.label]
        st = T("state", secret=S(p))
        user = ctx.prompt(
            log,
            "accuse",
            T("task_accuse") + (T("accuse_spy") if p.role == "Spy" else T("accuse_agent")),
            {"vote": T("reply_vote")},
            state=st,
            markers={"VALID_TARGETS": ", ".join(opts)},
        )
        o, fb = await ctx.ask(
            p,
            systems[p.seat],
            user,
            ("vote",),
            validate=lambda o: None if normalize_player(o.get("vote"), opts) else T("err_vote", opts=opts),
            fallback=lambda: {"thought": "(fallback)", "vote": rng.choice(opts)},
            phase="accuse",
            form=form(f_choice("vote", T("form_vote"), opts), context=st, submit=T("submit_vote")),
        )
        return p, normalize_player(o["vote"], opts), clip(o.get("thought"), 80)

    res = await asyncio.gather(*(vote(p) for p in players))
    tally: dict[str, int] = {}
    for _, t, _ in res:
        tally[t] = tally.get(t, 0) + 1
    top = max(tally.values())
    leaders = [l for l, c in tally.items() if c == top]
    accused = next(p for p in players if p.label == leaders[0]) if len(leaders) == 1 else None
    ctx.votes(
        T("votes_title"),
        {p.seat: seat_of(t) for p, t, _ in res},
        {p.seat: th for p, _, th in res},
        T("result_accused", label=accused.label) if accused else T("result_tie"),
    )
    log.append(T("log_votes", votes=T("vote_sep").join(T("vote_pair", voter=p.label, target=t) for p, t, _ in res)))

    guess = None
    if accused is spy:
        ctx.announce(T("ann_caught", label=spy.label), "good")
        log.append(T("log_caught", label=spy.label))
        st = T("state_caught")
        user = ctx.prompt(
            log,
            "guess_location",
            T("task_guess"),
            {"location": T("reply_location"), "speech": T("reply_last")},
            state=st,
            markers={"VALID_TARGETS": ", ".join(locs)},
        )
        o, fb = await ctx.ask(
            spy,
            systems[spy.seat],
            user,
            ("location",),
            validate=lambda o: None if _match_location(o.get("location"), lang) else T("err_location"),
            fallback=lambda: {"thought": "(fallback)", "location": rng.choice(locs), "speech": ""},
            phase="spy_guess",
            form=form(
                f_choice("location", T("form_guess"), locs, style="list"),
                f_text("speech", T("form_last"), 20, optional=True),
                context=st,
                submit=T("submit_guess"),
            ),
        )
        guess = _match_location(o["location"], lang)
        hit = guess == location
        ctx.act(
            spy.seat,
            T("act_guess"),
            T("act_guess_text", guess=guess, verdict=T("correct") if hit else T("wrong"), location=location),
            say=clip(o.get("speech"), 25),
            thought=clip(o.get("thought"), 80),
        )
        winner, reason = ("spy", T("win_spy_guess")) if hit else ("agents", T("win_agents"))
    elif accused:
        ctx.announce(T("ann_wrong", label=accused.label, spy=spy.label), "bad")
        winner, reason = "spy", T("win_wrong")
    else:
        ctx.announce(T("ann_tie", spy=spy.label), "bad")
        winner, reason = "spy", T("win_tie")

    ctx.announce(T("ann_location", location=location), "info")
    ctx.emit({"t": "end", "winner": winner, "reason": reason})
    return {
        "winner": winner,
        "end_reason": reason,
        "location": location,
        "spy_guess": guess,
        "player_results": team_results(players, winner),
    }


def extra_stats(records: list[dict]) -> dict:
    from collections import defaultdict

    S = defaultdict(lambda: defaultdict(int))
    for rec in records:
        seats = {p["seat"]: p for p in rec["players"]}
        spy = next(s for s, p in seats.items() if p["role"] == "Spy")
        for s, p in seats.items():
            k = "spy" if s == spy else "agent"
            S[p["model_name"]][f"{k}_games"] += 1
            S[p["model_name"]][f"{k}_wins"] += rec["winner"] == p["team"]
        for ev in rec["events"]:
            if ev["t"] == "votes":
                for v, t in ev["votes"].items():
                    if int(v) != spy:
                        S[seats[int(v)]["model_name"]]["agent_votes"] += 1
                        S[seats[int(v)]["model_name"]]["agent_votes_hit"] += int(t) == spy
        if rec.get("spy_guess"):
            S[seats[spy]["model_name"]]["spy_guesses"] += 1
            S[seats[spy]["model_name"]]["spy_guess_hits"] += rec["spy_guess"] == rec["location"]
    r = lambda a, b: round(a / b, 3) if b else None
    return {
        m: {
            "spy_win_rate": r(s["spy_wins"], s["spy_games"]),
            "spy_games": s["spy_games"],
            "agent_win_rate": r(s["agent_wins"], s["agent_games"]),
            "agent_vote_accuracy": r(s["agent_votes_hit"], s["agent_votes"]),
            "spy_location_guess": f"{s['spy_guess_hits']}/{s['spy_guesses']}",
        }
        for m, s in S.items()
    }
