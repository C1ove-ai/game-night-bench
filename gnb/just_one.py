from __future__ import annotations

import asyncio
import random
import re

from .common import GameContext, Player, clip, f_text, form, player_label, tr

KEY = "just_one"
TITLE = "Just One"
TITLE_ZH = "唯一线索"
EMOJI = "☝️"
BLURB = "Cooperative: help the guesser with one-word clues — but identical clues cancel out. Think different!"
BLURB_ZH = "合作猜词：每人给猜词者写一个词当线索，但撞车的线索会全部作废。想得和别人不一样才行！"
ROLES = None
N_ROUNDS = 6

MYSTERY = {
    "en": """volcano pirate chocolate telescope vampire guitar pyramid tornado umbrella dragon penguin skateboard
lighthouse astronaut wedding rainbow cactus samurai library hurricane mermaid snowman passport compass robot
detective carnival igloo submarine fireworks kangaroo dentist parachute treasure circus orchestra marathon
waterfall spaceship popcorn museum jungle sandcastle wizard coffee volleyball diamond karate subway""".split(),
    "zh": """火山 海盗 巧克力 望远镜 吸血鬼 吉他 金字塔 龙卷风 雨伞 熊猫 企鹅 滑板 灯塔 宇航员 婚礼 彩虹 仙人掌
图书馆 台风 美人鱼 雪人 护照 指南针 机器人 侦探 春节 饺子 火锅 长城 孙悟空 高考 外卖 广场舞 红包 奶茶
地铁 烟花 袋鼠 牙医 降落伞 宝藏 马戏团 交响乐 马拉松 瀑布 飞船 爆米花 博物馆 太极拳 月饼 冰淇淋 高铁""".split(),
}

TEXT = {
    "en": {
        "rules": """You are playing JUST ONE, a COOPERATIVE word game, with 6 players ({first} to {last}). Everyone is on the same team.

RULES
- Each round, one player is the Guesser. Everyone else sees the mystery word and secretly writes ONE single-word clue.
- Clues are compared before the Guesser sees them: IDENTICAL clues (same word, ignoring case/plurals) are ALL removed.
  Clues that contain the mystery word (or a form of it) are also removed.
- The Guesser then sees the surviving clues and makes one guess (or passes).
- The team scores 1 point per correct guess. There are {n} rounds. Aim for the highest team score together.
- Tip: obvious clues risk colliding with teammates; overly obscure clues won't help. Find a clue that is helpful AND unique.""",
        "you_are": "YOUR IDENTITY\nYou are {label}.",
        "identity": "You are {label}. Everyone is on one team — maximize the shared score.",
        "phase": "Round {r} · Guesser: {label} · Team score {score}",
        "board_title": "Round {r}",
        "board_text": "Guesser: {label}",
        "board_private": 'Mystery word: "{word}"',
        "log_round": "--- Round {r}: {label} is the Guesser ---",
        "clue_state": 'STATE: The mystery word is "{word}". {label} is guessing.',
        "err_clue": "clue must be exactly one word",
        "task_clue": "Write ONE single-word clue for the Guesser.",
        "reply_clue": '"<one word>"',
        "fallback_clue": "thing",
        "f_clue": "Your one-word clue",
        "submit_clue": "Submit clue",
        "clue_sep": ", ",
        "no_clues": "(no clues survived!)",
        "announce": "🧾 Clues shown to {label}: {clues}  ·  {n} cancelled",
        "guess_state": "STATE: You are the Guesser. Surviving clues: {clues}.",
        "task_guess": "Guess the mystery word (one word) or type PASS.",
        "reply_guess": '"<one word or PASS>"',
        "err_guess": "guess is empty",
        "f_guess": "Your guess (or PASS)",
        "submit_guess": "Guess",
        "kind_guess": "Guess",
        "guess_text": '"{guess}" — {verdict} (word: {word})',
        "correct_mark": "✅ CORRECT",
        "wrong_mark": "❌ wrong",
        "none": "none",
        "correct": "correct",
        "wrong": "wrong",
        "log_result": 'Surviving clues: {clues}. Cancelled: {cancelled}. {label} guessed "{guess}": {verdict}. The word was {word}.',
        "end_winner": "Team score {score}/{n}",
        "end_reason_event": "Cooperative score",
        "end_reason": "Team scored {score}/{n}",
    },
    "zh": {
        "rules": """你正在玩《唯一线索》（Just One），这是一款合作猜词游戏，共6名玩家（{first}到{last}），所有人同属一队。

规则
- 每轮有一名玩家担任猜词者。其他人都能看到神秘词，并各自偷偷写下一个词作为线索。
- 线索在交给猜词者之前会先互相比对：完全相同的线索（忽略空格和标点）会全部作废。
  包含神秘词、或被神秘词包含的线索，也会作废。
- 线索必须是一个词：不能有空格，不超过6个字。
- 猜词者看到剩下的线索后猜一次答案（也可以选择放弃）。
- 每猜对一次，全队得1分。一共{n}轮，大家齐心协力争取最高分。
- 小提示：太直白的线索容易和队友撞车，太冷门的线索又帮不上忙。要找一个既有用、又不容易和别人重复的词。""",
        "you_are": "你的身份\n你是{label}。",
        "identity": "你是{label}。所有人同属一队——一起把全队得分做到最高。",
        "phase": "第{r}轮 · 猜词者：{label} · 全队得分 {score}",
        "board_title": "第{r}轮",
        "board_text": "猜词者：{label}",
        "board_private": "神秘词：“{word}”",
        "log_round": "--- 第{r}轮：{label} 担任猜词者 ---",
        "clue_state": "状态：神秘词是“{word}”。由{label}来猜。",
        "err_clue": "线索必须是一个词：不能有空格，不超过6个字",
        "task_clue": "给猜词者写一个词作为线索（不能有空格，不超过6个字，不能包含神秘词）。",
        "reply_clue": '"<一个词>"',
        "fallback_clue": "东西",
        "f_clue": "你的线索（一个词）",
        "submit_clue": "提交线索",
        "clue_sep": "、",
        "no_clues": "（没有一条线索幸存！）",
        "announce": "🧾 给{label}看的线索：{clues}  ·  {n}条作废",
        "guess_state": "状态：你是猜词者。剩下的线索：{clues}。",
        "task_guess": "猜出神秘词（一个词），或者输入 PASS 放弃。",
        "reply_guess": '"<一个词，或 PASS>"',
        "err_guess": "猜测不能为空",
        "f_guess": "你的猜测（或 PASS）",
        "submit_guess": "猜词",
        "kind_guess": "猜测",
        "guess_text": "“{guess}” — {verdict}（答案：{word}）",
        "correct_mark": "✅ 猜对了",
        "wrong_mark": "❌ 猜错了",
        "none": "无",
        "correct": "猜对了",
        "wrong": "猜错了",
        "log_result": "剩下的线索：{clues}。作废的线索：{cancelled}。{label} 猜的是“{guess}”：{verdict}。答案是“{word}”。",
        "end_winner": "全队得分 {score}/{n}",
        "end_reason_event": "合作得分",
        "end_reason": "全队得分 {score}/{n}",
    },
}


def identity(p: Player, players: list[Player], lang: str = "en") -> str:
    return tr(TEXT, lang, "identity", label=p.label)


def rules_text(lang: str = "en") -> str:
    return tr(TEXT, lang, "rules", n=N_ROUNDS, first=player_label(1, lang), last=player_label(6, lang)).strip()


def norm(w: str, lang: str = "en") -> str:
    if lang == "zh":
        return re.sub(r"[\W_]+", "", str(w).lower())
    w = re.sub(r"[^a-z]", "", str(w).lower())
    for suf in ("ies", "es", "s"):
        if len(w) > 4 and w.endswith(suf):
            return w[: -len(suf)] + ("y" if suf == "ies" else "")
    return w


async def play(ctx: GameContext, players: list[Player], rng: random.Random) -> dict:
    lang = ctx.lang
    zh = lang == "zh"
    T = lambda k, **kw: tr(TEXT, lang, k, **kw)
    for p in players:
        p.team = "team"
    rules = rules_text(lang)
    systems = {p.seat: ctx.system(rules + "\n\n" + T("you_are", label=p.label)) for p in players}
    words = rng.sample(MYSTERY.get(lang, MYSTERY["en"]), N_ROUNDS)
    log: list[str] = []
    score = 0
    stats = {
        "clues": {p.seat: 0 for p in players},
        "clues_kept": {p.seat: 0 for p in players},
        "guesses": {p.seat: 0 for p in players},
        "guesses_right": {p.seat: 0 for p in players},
    }
    start = rng.randrange(len(players))

    for rnd in range(N_ROUNDS):
        guesser = players[(start + rnd) % len(players)]
        word = words[rnd]
        givers = [p for p in players if p is not guesser]
        ctx.phase(T("phase", r=rnd + 1, label=guesser.label, score=score))
        ctx.board(
            T("board_title", r=rnd + 1),
            T("board_text", label=guesser.label),
            private={p.seat: T("board_private", word=word.upper()) for p in givers},
        )
        log.append(T("log_round", r=rnd + 1, label=guesser.label))

        async def clue(p: Player):
            st = T("clue_state", word=word, label=guesser.label)

            def v(o):
                c = str(o.get("clue", "")).strip()
                if zh:
                    if not c or re.search(r"\s", c) or len(c) > 6 or not norm(c, lang):
                        return T("err_clue")
                    return None
                if not c or len(c.split()) != 1:
                    return T("err_clue")
                return None

            user = ctx.prompt(log, "give_clue", T("task_clue"), {"clue": T("reply_clue")}, state=st)
            o, fb = await ctx.ask(
                p,
                systems[p.seat],
                user,
                ("clue",),
                v,
                fallback=lambda: {"thought": "(fallback)", "clue": T("fallback_clue")},
                phase=f"r{rnd + 1}_clue",
                form=form(f_text("clue", T("f_clue"), 1), context=st, submit=T("submit_clue")),
            )
            raw = str(o["clue"]).strip()
            return p, (raw if zh else raw.split()[0]), clip(o.get("thought"), 60)

        res = await asyncio.gather(*(clue(p) for p in givers))
        counts: dict[str, int] = {}
        for _, c, _ in res:
            counts[norm(c, lang)] = counts.get(norm(c, lang), 0) + 1
        mw = norm(word, lang)
        kept, removed = [], []
        for p, c, th in res:
            stats["clues"][p.seat] += 1
            nc = norm(c, lang)
            if zh:
                bad = counts[nc] > 1 or not nc or mw in nc or nc in mw
            else:
                bad = counts[nc] > 1 or not nc or mw in nc or (len(nc) >= 4 and nc in mw)
            (removed if bad else kept).append((p, c, th))
            if not bad:
                stats["clues_kept"][p.seat] += 1
        ctx.emit(
            {
                "t": "clues",
                "round": rnd + 1,
                "guesser": guesser.seat,
                "word": word,
                "clues": {p.seat: {"clue": c, "kept": (p, c, th) in kept} for p, c, th in res},
                "thoughts": {p.seat: th for p, _, th in res},
                "visible_to": [p.seat for p in givers],
            }
        )
        clue_list = T("clue_sep").join(c.upper() for _, c, _ in kept) or T("no_clues")
        ctx.announce(T("announce", label=guesser.label, clues=clue_list, n=len(removed)), "info")
        st = T("guess_state", clues=clue_list)
        user = ctx.prompt(log, "guess_word", T("task_guess"), {"guess": T("reply_guess")}, state=st)
        o, fb = await ctx.ask(
            guesser,
            systems[guesser.seat],
            user,
            ("guess",),
            validate=lambda o: None if str(o.get("guess", "")).strip() else T("err_guess"),
            fallback=lambda: {"thought": "(fallback)", "guess": "PASS"},
            phase=f"r{rnd + 1}_guess",
            form=form(f_text("guess", T("f_guess"), 2), context=st, submit=T("submit_guess")),
        )
        g = str(o["guess"]).strip()
        right = norm(g, lang) == mw
        stats["guesses"][guesser.seat] += 1
        stats["guesses_right"][guesser.seat] += right
        score += right
        ctx.act(
            guesser.seat,
            T("kind_guess"),
            T("guess_text", guess=g, verdict=T("correct_mark") if right else T("wrong_mark"), word=word.upper()),
            thought=clip(o.get("thought"), 70),
        )
        log.append(
            T(
                "log_result",
                clues=clue_list,
                cancelled=T("clue_sep").join(c for _, c, _ in removed) or T("none"),
                label=guesser.label,
                guess=g,
                verdict=T("correct") if right else T("wrong"),
                word=word,
            )
        )

    results = {p.seat: {"won": score >= N_ROUNDS // 2 + 1, "score": float(score)} for p in players}
    ctx.emit({"t": "end", "winner": T("end_winner", score=score, n=N_ROUNDS), "reason": T("end_reason_event")})
    return {
        "winner": f"team {score}/{N_ROUNDS}",
        "end_reason": T("end_reason", score=score, n=N_ROUNDS),
        "team_score": score,
        "player_results": results,
        "extra": stats,
    }


def extra_stats(records: list[dict]) -> dict:
    from collections import defaultdict

    S = defaultdict(lambda: defaultdict(int))
    for rec in records:
        ex = rec.get("extra", {})
        for p in rec["players"]:
            s, m = str(p["seat"]), p["model_name"]
            for k in ("clues", "clues_kept", "guesses", "guesses_right"):
                S[m][k] += ex.get(k, {}).get(s, 0)
    r = lambda a, b: round(a / b, 3) if b else None
    return {
        m: {"clue_survival_rate": r(s["clues_kept"], s["clues"]), "guess_accuracy": r(s["guesses_right"], s["guesses"])}
        for m, s in S.items()
    }
