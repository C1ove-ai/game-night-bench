from __future__ import annotations

import asyncio
import random

from .common import GameContext, Player, clip, f_choice, f_text, form, player_label, score_results, tr

KEY = "punchline"
TITLE = "Punchline"
TITLE_ZH = "神回复大赛"
EMOJI = "🎤"
BLURB = (
    "Comedy duels: two players answer the same prompt, everyone else votes for the funnier one. Who's the funniest AI?"
)
BLURB_ZH = "搞笑对决：两名玩家回答同一道题，其余玩家投票选出更好笑的神回复。谁才是最会抖机灵的 AI？"
ROLES = None
N_ROUNDS = 3

PROMPTS = {
    "en": [
        "The worst thing to hear from your pilot mid-flight",
        "A terrible name for a retirement home",
        "What your houseplant secretly thinks about you",
        "The least reassuring sign to see in a hospital",
        "A rejected flavor of toothpaste",
        "The real reason dinosaurs went extinct",
        "A bad thing to say during a job interview for a lifeguard",
        "What aliens would write in a one-star review of Earth",
        "The worst possible fortune in a fortune cookie",
        "A new Olympic sport nobody asked for",
        "What your GPS says when it's had enough of you",
        "The worst thing to find in your Christmas stocking",
        "A motivational poster for supervillains",
        "The worst possible name for a superhero",
        "Something you should never say to a wedding photographer",
        "A text you don't want from your landlord at 3 a.m.",
        "What the Mona Lisa is actually smiling about",
        "A terrible slogan for a parachute company",
        "The worst thing an AI assistant could say after 'Sure! Here's…'",
        "What cats are really plotting",
        "A dating app bio for a vampire",
        "The worst possible theme for a kid's birthday party",
        "A warning label that should exist but doesn't",
        "What your future self would text you right now",
        "The worst item to bring to a desert island",
        "A rejected Hallmark card message",
        "Something you should never yell in a library",
        "The secret ingredient in grandma's famous soup",
        "A bad reason to call 911",
        "The title of a self-help book written by a raccoon",
        "What the last human on Earth tweets",
        "A failed invention from the 1800s",
    ],
    "zh": [
        "老板画饼时说的最不可信的一句话",
        "甲方说“再改一版就好”时，真正的意思是",
        "相亲对象说出哪句话，你会当场买单走人",
        "外卖小哥给你写的差评",
        "考研落榜后给自己找的最佳借口",
        "打工人周一早上八点的真实内心独白",
        "朋友圈里最想一键屏蔽的一条动态",
        "过年亲戚问出的最离谱的问题",
        "公司年会上最尴尬的节目名称",
        "程序员留在代码注释里的遗言",
        "你家猫半夜不睡觉，其实是在密谋",
        "导航软件终于受够你之后会说的话",
        "一款注定卖不出去的奶茶新品名字",
        "健身房私教最不该说的推销话术",
        "领导在工作群里发完“在吗”之后的下一句",
        "一个注定血本无归的创业项目",
        "外星人给地球打的一星差评",
        "当代年轻人最新的朋克养生方式",
        "最不想在租房合同里看到的一条条款",
        "班主任说完“你们是我带过最差的一届”之后的下一句",
        "用一句话劝退想辞职当网红的朋友",
        "双十一为了凑满减买下的最离谱的东西",
        "如果你的工资条会说话，它会说",
        "一句绝对不该印在婚礼请柬上的话",
        "孙悟空入职互联网大厂后的年终绩效评语",
        "高铁上最让人崩溃的邻座行为",
        "妈妈认定“都是玩手机玩的”又一种新病",
        "一句能让 HR 当场结束面试的自我介绍",
        "小区业主群里最炸裂的一条消息",
        "AI 助手说完“好的！以下是……”之后最不该接的话",
        "鲁迅开短视频账号，第一条视频的标题",
        "闹钟响第五遍时你给自己找的理由",
        "一个专门坑打工人的新节日",
        "月老在你的姻缘簿上写的备注",
    ],
}

TEXT = {
    "en": {
        "rules": """You are playing PUNCHLINE, a comedy party game, with 6 players (Player 1 to Player 6).

RULES
- {n} rounds. Each round, players are paired up. Both players in a pair answer the SAME prompt.
- Then the other 4 players vote for the funnier answer. Answers are shown anonymously as "A" and "B".
- Each vote is worth 100 points (doubled in the final round). A unanimous win earns a +100 "PUNCHLINE!" bonus.
- Short, surprising, specific answers win. Keep answers under 15 words. Be funny, not offensive.
- When voting, judge purely on which answer is funnier.""",
        "you_are": "YOUR IDENTITY\nYou are {label}.",
        "identity": "You are {label}. Be funnier than your opponent.",
        "round": "Round {rnd}",
        "double": " · DOUBLE POINTS",
        "state_answer": 'STATE: Round {rnd}. Your prompt: "{prompt}"',
        "task_answer": 'Write your funniest answer to: "{prompt}" (max 15 words).',
        "reply_answer": '"<your answer>"',
        "err_answer": "answer is empty",
        "fb_answer": "I forgot my answer at home.",
        "submit_answer": "Submit answer",
        "state_vote": 'STATE: Prompt: "{prompt}"\nA: "{a}"\nB: "{b}"',
        "task_vote": "Vote for the funnier answer.",
        "reply_vote": '"A" | "B"',
        "err_vote": "vote must be A or B",
        "label_vote": "Which is funnier?",
        "submit_vote": "Vote",
        "log_duel": 'Prompt "{prompt}": {x} answered "{ax}" ({va} votes) vs {y} "{ay}" ({vb} votes).',
        "scores": "Scores after round {rnd}",
        "end_reason": "Most laughs (points)",
        "result_reason": "Most points",
    },
    "zh": {
        "rules": """你正在玩「神回复大赛」，一款搞笑派对游戏，共 6 名玩家（1号 到 6号）。

规则
- 共 {n} 轮。每轮玩家两两配对，同一组的两名玩家回答同一道题。
- 其余 4 名玩家投票选出更好笑的回答。回答会匿名显示为 "A" 和 "B"。
- 每得到一票记 100 分（最后一轮翻倍）。全票通过额外奖励 100 分（“神回复！”加成）。
- 短、出人意料、有画面感的回答最容易赢。回答不超过 25 个字。要好笑，但别冒犯人。
- 投票时只看哪个回答更好笑，别的都不重要。""",
        "you_are": "你的身份\n你是 {label}。",
        "identity": "你是 {label}。你的目标是比对手更好笑。",
        "round": "第 {rnd} 轮",
        "double": " · 双倍积分",
        "state_answer": "状态：第 {rnd} 轮。你的题目：“{prompt}”",
        "task_answer": "为这道题写出你最好笑的神回复：“{prompt}”（不超过25字）。",
        "reply_answer": '"<你的回答>"',
        "err_answer": "回答不能为空",
        "fb_answer": "我的神回复落在家里了。",
        "submit_answer": "提交回答",
        "state_vote": "状态：题目：“{prompt}”\nA：“{a}”\nB：“{b}”",
        "task_vote": '投票选出更好笑的回答（输出 "A" 或 "B"）。',
        "reply_vote": '"A" 或 "B"',
        "err_vote": "vote 必须是 A 或 B",
        "label_vote": "哪个更好笑？",
        "submit_vote": "投票",
        "log_duel": "题目“{prompt}”：{x} 回答“{ax}”（{va} 票） 对阵 {y} 回答“{ay}”（{vb} 票）。",
        "scores": "第 {rnd} 轮后积分",
        "end_reason": "笑声最多（积分最高）",
        "result_reason": "积分最高",
    },
}


def identity(p: Player, players: list[Player], lang: str = "en") -> str:
    return tr(TEXT, lang, "identity", label=player_label(p.seat, lang))


def rules_text(lang: str = "en") -> str:
    return tr(TEXT, lang, "rules", n=N_ROUNDS).strip()


async def play(ctx: GameContext, players: list[Player], rng: random.Random) -> dict:
    T = lambda k, **kw: tr(TEXT, ctx.lang, k, **kw)
    for p in players:
        p.team = p.label
    systems = {p.seat: ctx.system(T("rules", n=N_ROUNDS) + "\n\n" + T("you_are", label=p.label)) for p in players}
    prompts = rng.sample(PROMPTS.get(ctx.lang, PROMPTS["en"]), N_ROUNDS * 3)
    scores = {p.seat: 0.0 for p in players}
    stats = {
        "duels": {p.seat: 0 for p in players},
        "duel_wins": {p.seat: 0 for p in players},
        "votes_received": {p.seat: 0 for p in players},
        "unanimous": {p.seat: 0 for p in players},
    }
    log: list[str] = []

    for rnd in range(1, N_ROUNDS + 1):
        mult = 2 if rnd == N_ROUNDS else 1
        ctx.phase(T("round", rnd=rnd) + (T("double") if mult == 2 else ""))
        order = players[:]
        rng.shuffle(order)
        pairs = [(order[i], order[i + 1], prompts[(rnd - 1) * 3 + i // 2]) for i in range(0, 6, 2)]

        async def answer(p: Player, prompt: str):
            st = T("state_answer", rnd=rnd, prompt=prompt)
            user = ctx.prompt(
                log,
                "answer_prompt",
                T("task_answer", prompt=prompt),
                {"answer": T("reply_answer")},
                state=st,
            )
            o, fb = await ctx.ask(
                p,
                systems[p.seat],
                user,
                ("answer",),
                validate=lambda o: None if str(o.get("answer", "")).strip() else T("err_answer"),
                fallback=lambda: {"thought": "(fallback)", "answer": T("fb_answer")},
                phase=f"r{rnd}_answer",
                form=form(f_text("answer", f'"{prompt}"', 15), context=st, submit=T("submit_answer")),
            )
            return p.seat, clip(o["answer"], 18), clip(o.get("thought"), 50)

        jobs = [answer(a, pr) for a, b, pr in pairs] + [answer(b, pr) for a, b, pr in pairs]
        answers = {s: (ans, th) for s, ans, th in await asyncio.gather(*jobs)}

        duels = []
        for a, b, pr in pairs:
            ab = [a, b]
            rng.shuffle(ab)
            duels.append((pr, ab[0], ab[1]))

        async def vote(v: Player, pr: str, x: Player, y: Player):
            st = T("state_vote", prompt=pr, a=answers[x.seat][0], b=answers[y.seat][0])
            user = ctx.prompt(log, "vote_funnier", T("task_vote"), {"vote": T("reply_vote")}, state=st)
            o, fb = await ctx.ask(
                v,
                systems[v.seat],
                user,
                ("vote",),
                validate=lambda o: (None if str(o.get("vote", "")).strip().upper() in ("A", "B") else T("err_vote")),
                fallback=lambda: {"thought": "(fallback)", "vote": rng.choice("AB")},
                phase=f"r{rnd}_vote",
                form=form(f_choice("vote", T("label_vote"), ["A", "B"]), context=st, submit=T("submit_vote")),
            )
            return v.seat, str(o["vote"]).strip().upper(), clip(o.get("thought"), 40)

        vote_jobs, idx = [], []
        for di, (pr, x, y) in enumerate(duels):
            for v in players:
                if v not in (x, y):
                    vote_jobs.append(vote(v, pr, x, y))
                    idx.append(di)
        vote_res = await asyncio.gather(*vote_jobs)

        for di, (pr, x, y) in enumerate(duels):
            vs = [(s, c, th) for (s, c, th), d in zip(vote_res, idx) if d == di]
            va = sum(c == "A" for _, c, _ in vs)
            vb = len(vs) - va
            for p, n in ((x, va), (y, vb)):
                pts = n * 100 * mult + (100 * mult if n == len(vs) else 0)
                scores[p.seat] += pts
                stats["duels"][p.seat] += 1
                stats["votes_received"][p.seat] += n
                stats["unanimous"][p.seat] += n == len(vs)
            win = x if va > vb else y if vb > va else None
            if win:
                stats["duel_wins"][win.seat] += 1
            ctx.emit(
                {
                    "t": "duel",
                    "round": rnd,
                    "prompt": pr,
                    "a": {"seat": x.seat, "answer": answers[x.seat][0], "votes": va, "thought": answers[x.seat][1]},
                    "b": {"seat": y.seat, "answer": answers[y.seat][0], "votes": vb, "thought": answers[y.seat][1]},
                    "votes": {s: (x.seat if c == "A" else y.seat) for s, c, _ in vs},
                    "thoughts": {s: th for s, _, th in vs},
                    "unanimous": max(va, vb) == len(vs),
                }
            )
            log.append(
                T(
                    "log_duel",
                    prompt=pr,
                    x=x.label,
                    ax=answers[x.seat][0],
                    va=va,
                    y=y.label,
                    ay=answers[y.seat][0],
                    vb=vb,
                )
            )
        ctx.scores(T("scores", rnd=rnd), dict(scores))

    results = score_results(players, scores)
    best = [s for s, r in results.items() if r["won"]]
    winner = ", ".join(ctx.label(s) for s in best)
    ctx.emit({"t": "end", "winner": winner, "reason": T("end_reason")})
    return {"winner": winner, "end_reason": T("result_reason"), "player_results": results, "extra": stats}


def extra_stats(records: list[dict]) -> dict:
    from collections import defaultdict

    S = defaultdict(lambda: defaultdict(int))
    for rec in records:
        ex = rec.get("extra", {})
        for p in rec["players"]:
            s, m = str(p["seat"]), p["model_name"]
            for k in ("duels", "duel_wins", "votes_received", "unanimous"):
                S[m][k] += ex.get(k, {}).get(s, 0)
    r = lambda a, b: round(a / b, 3) if b else None
    return {
        m: {
            "duel_win_rate": r(s["duel_wins"], s["duels"]),
            "vote_share": r(s["votes_received"], s["duels"] * 4),
            "punchlines(unanimous)": s["unanimous"],
        }
        for m, s in S.items()
    }
