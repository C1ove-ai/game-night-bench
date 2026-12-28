from __future__ import annotations

import asyncio
import random
import re

from .common import (
    GameContext,
    Player,
    clip,
    f_choice,
    f_text,
    form,
    normalize_player,
    player_label,
    seat_of,
    team_results,
    tr,
)

KEY = "undercover"
TITLE = "Who Is the Undercover?"
TITLE_ZH = "谁是卧底"
EMOJI = "🕵️"
BLURB = "Describe your secret word. One player has a different word — nobody knows who, maybe not even them."
BLURB_ZH = "轮流描述你拿到的词。有一个人的词和大家不一样——没人知道是谁，可能连他自己都不知道。"
ROLES = ["Undercover"] + ["Civilian"] * 5
ROLE_ZH = {"Undercover": "卧底", "Civilian": "平民"}

TABLE_SIZE = 6
MAX_ROUNDS = 5

WORD_PAIRS = {
    "en": [
        ("coffee", "tea"),
        ("piano", "organ"),
        ("Batman", "Spider-Man"),
        ("pizza", "sandwich"),
        ("Netflix", "YouTube"),
        ("lion", "tiger"),
        ("soccer", "rugby"),
        ("iPhone", "iPad"),
        ("beach", "swimming pool"),
        ("wine", "champagne"),
        ("Harry Potter", "The Lord of the Rings"),
        ("airplane", "helicopter"),
        ("dentist", "surgeon"),
        ("umbrella", "raincoat"),
        ("vampire", "zombie"),
        ("chess", "checkers"),
        ("Instagram", "TikTok"),
        ("sushi", "ramen"),
        ("gym", "yoga studio"),
        ("wedding", "birthday party"),
        ("Titanic", "Avatar"),
        ("bicycle", "motorcycle"),
        ("snow", "ice"),
        ("library", "bookstore"),
        ("lipstick", "lip gloss"),
        ("Christmas", "Thanksgiving"),
        ("Mars", "Moon"),
        ("McDonald's", "KFC"),
        ("elevator", "escalator"),
        ("pillow", "blanket"),
        ("ghost", "alien"),
        ("marathon", "sprint"),
        ("honey", "maple syrup"),
        ("subway", "bus"),
        ("Mozart", "Beethoven"),
        ("wolf", "husky"),
        ("cheesecake", "tiramisu"),
        ("email", "text message"),
        ("diamond", "pearl"),
        ("Tesla", "Porsche"),
    ],
    "zh": [
        ("饺子", "包子"),
        ("牛奶", "豆浆"),
        ("眉毛", "胡子"),
        ("情人节", "七夕"),
        ("火锅", "麻辣烫"),
        ("蝴蝶", "蜜蜂"),
        ("麻雀", "乌鸦"),
        ("西瓜", "哈密瓜"),
        ("口红", "唇膏"),
        ("洗发水", "护发素"),
        ("筷子", "勺子"),
        ("薯条", "薯片"),
        ("孙悟空", "猪八戒"),
        ("包青天", "狄仁杰"),
        ("鸡蛋", "鸭蛋"),
        ("警察", "保安"),
        ("老师", "教授"),
        ("结婚", "订婚"),
        ("电动车", "摩托车"),
        ("高铁", "动车"),
        ("奶茶", "咖啡"),
        ("春节", "元宵节"),
        ("白菜", "生菜"),
        ("橙子", "橘子"),
        ("牙刷", "牙膏"),
        ("拖鞋", "凉鞋"),
        ("眼镜", "墨镜"),
        ("蚊子", "苍蝇"),
        ("关羽", "张飞"),
        ("图书馆", "书店"),
        ("葡萄", "提子"),
        ("富二代", "高富帅"),
        ("剪刀", "指甲刀"),
        ("保温杯", "暖水瓶"),
        ("周杰伦", "林俊杰"),
        ("甄嬛传", "如懿传"),
        ("粽子", "月饼"),
        ("地铁", "公交"),
        ("微波炉", "烤箱"),
        ("冠军", "状元"),
        ("微信", "支付宝"),
        ("烧烤", "麻辣香锅"),
    ],
}

STOPWORDS = {"the", "of", "a", "an", "and"}

TEXT = {
    "en": {
        "rules": """You are playing the party game "Who Is the Undercover?" with 6 players (Player 1 to Player 6).

RULES
- 5 players are Civilians and received the SAME secret word. 1 player is the Undercover and received a DIFFERENT but related word.
- Nobody is told their role. You only know your own word. Use the other players' descriptions to work out whether YOU might be the Undercover.
- Each round, every remaining player gives ONE short public description of their word (max 20 words).
- You must NOT say your secret word, any part of it, or a direct translation. Doing so eliminates you immediately.
- Too obvious a description helps the Undercover guess the Civilians' word; too vague a description makes you look suspicious.
- After all descriptions, every remaining player publicly votes to eliminate one other player. Most votes is eliminated and their role is revealed. A tie eliminates nobody.
- Civilians win as soon as the Undercover is eliminated. The Undercover wins by surviving until only 3 players remain, or after {max_rounds} rounds.
- If you suspect you are the Undercover, blend in with the majority and steer suspicion onto someone else.""",
        "identity_block": 'YOUR IDENTITY\nYou are {label}. Your secret word is: "{word}".',
        "identity": (
            'You are {label}. Your secret word is "{word}". '
            "You do NOT know whether you are a Civilian or the Undercover — work it out from the others."
        ),
        "phase_round": "Round {rnd}",
        "log_desc_header": "--- Round {rnd} descriptions ---",
        "task_describe": ("Round {rnd}: it is your turn to describe your word. Players still in the game: {alive}."),
        "reply_suspect": '"yes" | "no" | "unsure"',
        "reply_description": '"<public description, max 20 words>"',
        "err_empty": "description is empty",
        "fallback_desc": "It is something many people know.",
        "form_describe": "Describe your word without saying it",
        "form_word": 'Your secret word: "{word}"',
        "submit_describe": "Say it",
        "log_desc": '{label}: "{desc}"',
        "log_leak": "!! {label} said their secret word and is eliminated. They were a {role}.",
        "reason_leak": "Undercover leaked their own word",
        "reason_final3": "Undercover survived to the final 3",
        "reason_voted": "Undercover voted out in round {rnd}",
        "reason_rounds": "Undercover survived {n} rounds",
        "log_vote_header": "--- Round {rnd} vote ---",
        "task_vote": (
            "Round {rnd}: all descriptions are in. Vote to eliminate the player you believe is the Undercover "
            "(if you think YOU are the Undercover, vote for whoever keeps you safest)."
        ),
        "reply_vote": '"Player N"',
        "err_vote": "vote must be one of {targets}",
        "form_vote": "Vote to eliminate",
        "submit_vote": "Cast vote",
        "log_voted": "{voter} voted for {target}.",
        "log_out": "Result: {label} is eliminated with {top} votes. They were a {role}.",
        "log_tie": "Result: tie between {leaders} — nobody is eliminated.",
        "sep": ", ",
    },
    "zh": {
        "rules": """你正在玩聚会游戏「谁是卧底」，共6名玩家（1号到6号）。

游戏规则
- 5名玩家是平民，拿到的是同一个词；1名玩家是卧底，拿到的是一个与之相关但不同的词。
- 没有人会被告知自己的身份，你只知道自己的词。要根据其他人的描述，判断你自己是不是卧底。
- 每一轮，所有在场玩家依次用一句话公开描述自己的词（不超过30字）。
- 描述中不能出现自己的词；如果词有三个字或以上，也不能出现其中任意相邻的两个字，否则立即出局。
- 描述得太直白，会帮卧底猜出平民的词；描述得太含糊，又会让你显得可疑。
- 所有人描述完后，在场玩家公开投票，选出一名其他玩家出局。得票最多者出局并公布身份；平票则无人出局。
- 卧底一旦出局，平民立即获胜。卧底只要坚持到场上只剩3人，或撑过{max_rounds}轮，就获胜。
- 如果你怀疑自己是卧底，就尽量贴着大多数人的描述说，把怀疑引到别人身上。""",
        "identity_block": "你的身份\n你是{label}。你的词是：「{word}」。",
        "identity": "你是{label}，你的词是「{word}」。你并不知道自己是平民还是卧底——请从其他人的描述中推断。",
        "phase_round": "第{rnd}轮",
        "log_desc_header": "--- 第{rnd}轮 描述 ---",
        "task_describe": (
            "第{rnd}轮：轮到你描述自己的词了。仍在场的玩家：{alive}。\n"
            "am_i_undercover 表示你是否觉得自己是卧底：yes=是，no=不是，unsure=不确定。"
        ),
        "reply_suspect": '"yes" 或 "no" 或 "unsure"',
        "reply_description": '"<公开描述，不超过30字>"',
        "err_empty": "description 不能为空",
        "fallback_desc": "这是很多人都知道的东西。",
        "form_describe": "描述你的词，但不能说出它",
        "form_word": "你的词：「{word}」",
        "submit_describe": "发言",
        "log_desc": "{label}：「{desc}」",
        "log_leak": "!! {label}说出了自己的词，直接出局。其身份是{role}。",
        "reason_leak": "卧底说出了自己的词",
        "reason_final3": "卧底坚持到了最后3人",
        "reason_voted": "卧底在第{rnd}轮被投票出局",
        "reason_rounds": "卧底撑过了{n}轮",
        "log_vote_header": "--- 第{rnd}轮 投票 ---",
        "task_vote": (
            "第{rnd}轮：所有人都描述完了。请投票淘汰你认为是卧底的玩家"
            "（如果你觉得自己才是卧底，就投给最能保护你的那个人）。"
        ),
        "reply_vote": '"N号"',
        "err_vote": "vote 必须是以下之一：{targets}",
        "form_vote": "投票淘汰",
        "submit_vote": "投票",
        "log_voted": "{voter}投给了{target}。",
        "log_out": "结果：{label}以{top}票出局，其身份是{role}。",
        "log_tie": "结果：{leaders}平票，无人出局。",
        "sep": "、",
    },
}


def role_name(role: str, lang: str = "en") -> str:
    return ROLE_ZH.get(role, role) if lang == "zh" else role


def leaks_word(text: str, word: str, lang: str = "en") -> bool:
    if lang == "zh":
        t = re.sub(r"\s+", "", str(text)).lower()
        w = re.sub(r"\s+", "", str(word)).lower()
        if not w:
            return False
        if w in t:
            return True
        return len(w) >= 3 and any(w[i : i + 2] in t for i in range(len(w) - 1))
    norm = re.sub(r"[^a-z0-9]+", " ", text.lower())
    tokens = [t for t in re.sub(r"[^a-z0-9]+", " ", word.lower()).split() if t not in STOPWORDS]
    if len(tokens) > 1:
        tokens = [t for t in tokens if len(t) >= 4] or tokens
    return any(re.search(rf"\b{re.escape(t)}(s|es)?\b", norm) for t in tokens)


async def play(
    ctx: GameContext, players: list[Player], rng: random.Random, pair: tuple[str, str] | None = None
) -> dict:
    T = lambda k, **kw: tr(TEXT, ctx.lang, k, **kw)
    pair = pair or rng.choice(WORD_PAIRS.get(ctx.lang, WORD_PAIRS["en"]))
    civ_word, spy_word = pair if rng.random() < 0.5 else (pair[1], pair[0])
    spy = next((p for p in players if p.role == "Undercover"), None) or rng.choice(players)
    for p in players:
        p.role, p.team = ("Undercover", "undercover") if p is spy else ("Civilian", "civilians")
        p.word = spy_word if p is spy else civ_word

    def system_for(p: Player) -> str:
        return ctx.system(T("rules", max_rounds=MAX_ROUNDS) + "\n\n" + T("identity_block", label=p.label, word=p.word))

    ctx.emit({"t": "setup", "civilian_word": civ_word, "undercover_word": spy_word, "undercover_seat": spy.seat})
    log: list[str] = []
    winner, reason = None, ""
    start = 0

    for rnd in range(1, MAX_ROUNDS + 1):
        alive = [p for p in players if p.alive]
        ctx.emit({"t": "phase", "text": T("phase_round", rnd=rnd)})
        log.append(T("log_desc_header", rnd=rnd))
        order = alive[start % len(alive) :] + alive[: start % len(alive)]

        for p in order:
            if not p.alive:
                continue
            user = ctx.prompt(
                log,
                "describe",
                T("task_describe", rnd=rnd, alive=", ".join(x.label for x in players if x.alive)),
                {"am_i_undercover": T("reply_suspect"), "description": T("reply_description")},
            )
            obj, fb = await ctx.ask(
                p,
                system_for(p),
                user,
                ("description",),
                validate=lambda o: None if str(o.get("description", "")).strip() else T("err_empty"),
                fallback=lambda: {
                    "thought": "(fallback)",
                    "am_i_undercover": "unsure",
                    "description": T("fallback_desc"),
                },
                phase=f"r{rnd}_describe",
                form=form(
                    f_text("description", T("form_describe"), 20),
                    context=T("form_word", word=p.word),
                    submit=T("submit_describe"),
                ),
            )
            desc = clip(obj.get("description"), 25)
            leaked = leaks_word(desc, p.word, ctx.lang)
            ctx.emit(
                {
                    "t": "speech",
                    "kind": "describe",
                    "round": rnd,
                    "seat": p.seat,
                    "text": desc,
                    "thought": clip(obj.get("thought"), 80),
                    "self_suspect": str(obj.get("am_i_undercover", "")).lower(),
                    "fallback": fb,
                    "leaked": leaked,
                }
            )
            log.append(T("log_desc", label=p.label, desc=desc))
            if leaked:
                p.alive = False
                log.append(T("log_leak", label=p.label, role=role_name(p.role, ctx.lang)))
                ctx.emit({"t": "elimination", "seat": p.seat, "role": p.role, "reason": "leaked_word"})
                if p is spy:
                    winner, reason = "civilians", T("reason_leak")
                    break
                if sum(x.alive for x in players) <= 3:
                    winner, reason = "undercover", T("reason_final3")
                    break
        if winner:
            break

        alive = [p for p in players if p.alive]
        log.append(T("log_vote_header", rnd=rnd))

        async def vote(p: Player):
            targets = [x.label for x in alive if x is not p]
            user = ctx.prompt(
                log,
                "vote_eliminate",
                T("task_vote", rnd=rnd),
                {"am_i_undercover": T("reply_suspect"), "vote": T("reply_vote")},
                markers={"VALID_TARGETS": ", ".join(targets)},
            )
            obj, fb = await ctx.ask(
                p,
                system_for(p),
                user,
                ("vote",),
                validate=lambda o: (
                    None if normalize_player(o.get("vote"), targets) else T("err_vote", targets=targets)
                ),
                fallback=lambda: {"thought": "(fallback)", "am_i_undercover": "unsure", "vote": rng.choice(targets)},
                phase=f"r{rnd}_vote",
                form=form(f_choice("vote", T("form_vote"), targets), submit=T("submit_vote")),
            )
            return p, normalize_player(obj.get("vote"), targets) or rng.choice(targets), obj, fb

        results = await asyncio.gather(*(vote(p) for p in alive))
        tally: dict[str, int] = {}
        votes, thoughts, suspects = {}, {}, {}
        for p, target, obj, fb in results:
            tally[target] = tally.get(target, 0) + 1
            votes[p.seat] = seat_of(target)
            thoughts[p.seat] = clip(obj.get("thought"), 80)
            suspects[p.seat] = str(obj.get("am_i_undercover", "")).lower()
            log.append(T("log_voted", voter=p.label, target=target))
        top = max(tally.values())
        leaders = [lbl for lbl, c in tally.items() if c == top]
        eliminated = None
        if len(leaders) == 1:
            eliminated = next(x for x in players if x.label == leaders[0])
            eliminated.alive = False
            log.append(T("log_out", label=eliminated.label, top=top, role=role_name(eliminated.role, ctx.lang)))
        else:
            log.append(T("log_tie", leaders=T("sep").join(leaders)))
        ctx.emit(
            {
                "t": "votes",
                "round": rnd,
                "votes": votes,
                "thoughts": thoughts,
                "self_suspect": suspects,
                "eliminated": eliminated.seat if eliminated else None,
                "tally": tally,
            }
        )
        if eliminated:
            ctx.emit({"t": "elimination", "seat": eliminated.seat, "role": eliminated.role, "reason": "voted_out"})
            if eliminated is spy:
                winner, reason = "civilians", T("reason_voted", rnd=rnd)
                break
        if sum(x.alive for x in players) <= 3:
            winner, reason = "undercover", T("reason_final3")
            break
        start += 1

    if not winner:
        winner, reason = "undercover", T("reason_rounds", n=MAX_ROUNDS)
    ctx.emit({"t": "end", "winner": winner, "reason": reason})
    return {
        "winner": winner,
        "end_reason": reason,
        "word_pair": {"civilian": civ_word, "undercover": spy_word},
        "player_results": team_results(players, winner),
    }


def identity(p: Player, players: list[Player], lang: str = "en") -> str:
    return tr(TEXT, lang, "identity", label=player_label(p.seat, lang), word=p.word)


def rules_text(lang: str = "en") -> str:
    return tr(TEXT, lang, "rules", max_rounds=MAX_ROUNDS)
