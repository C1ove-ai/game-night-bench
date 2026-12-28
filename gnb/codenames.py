from __future__ import annotations

import random
import re

from .common import (
    GameContext,
    Player,
    assign_roles,
    clip,
    f_multi,
    f_number,
    f_text,
    form,
    team_results,
    to_int,
    tr,
)

KEY = "codenames"
TITLE = "Codenames"
TITLE_ZH = "机密代号"
EMOJI = "🟥"
BLURB = "Red vs Blue. Spymasters give one-word clues; operatives must find their agents and avoid the assassin."
BLURB_ZH = "红蓝对抗：队长用一个词给出线索，特工们要找出自家的特工，千万别碰到刺客。"
ROLES = ["Red Spymaster", "Red Operative", "Red Operative", "Blue Spymaster", "Blue Operative", "Blue Operative"]
MAX_TURNS = 16

ROLE_ZH = {
    "Red Spymaster": "红队队长",
    "Red Operative": "红队特工",
    "Blue Spymaster": "蓝队队长",
    "Blue Operative": "蓝队特工",
}

WORDS = {
    "en": """apple bank bark bat battery beach bear bell berlin board bolt bomb bond boot bottle bow box bridge brush buck
bug button calf canada capital car card carrot cast castle cat cell center chair change charge check chest china
chocolate church circle cliff cloak club code cold comic compound concert conductor contract cook copper cotton court
cover crane crash cricket cross crown cycle dance date day death deck degree diamond dice dinosaur doctor dog draft
dragon dress drill drop duck dwarf eagle egypt embassy engine england europe eye face fair fall fan fence field fighter
figure file film fire fish flute fly foot force forest fork france game gas genius germany ghost giant glass glove gold
grace grass greece green ground ham hand hawk head heart helicopter hole hollywood honey hood hook horn horse hospital
hotel ice iron jack jam jet jupiter kangaroo ketchup key kid king kiwi knife knight lab lap laser lawyer lead lemon
leprechaun life light limousine line link lion litter lock log london luck mail mammoth maple marble march mass match
mercury mexico microscope mine mint missile model mole moon moscow mount mouse mouth mug nail needle net night ninja
note novel nurse nut octopus oil olive olympus opera orange organ palm pan pants paper parachute park part pass paste
penguin phoenix piano pie pilot pin pipe pirate pistol pit pitch plane plastic plate platypus play plot point poison
pole police pool port post pound press princess pumpkin pupil pyramid queen rabbit racket ray revolution ring robin
robot rock rome root rose roulette round row ruler satellite saturn scale school scientist scorpion screen scuba seal
server shadow shakespeare shark ship shoe shop shot sink skyscraper slip slug smuggler snow snowman sock soldier soul
sound space spell spider spike spine spot spring spy square stadium staff star state stick stock straw stream strike
string sub suit superhero swing switch table tablet tag tail tap teacher telescope temple theater thief thumb tick tie
time tokyo tooth torch tower track train triangle trip trunk tube turkey undertaker unicorn vacuum van vet wake wall
war washer washington watch water wave web well whale whip wind witch worm yard""".split(),
    "zh": """苹果 香蕉 西瓜 葡萄 橘子 柠檬 草莓 菠萝 桃子 樱桃 银行 医院 学校 公园 机场 车站 码头 超市 酒店 餐厅
熊猫 老虎 狮子 大象 猴子 兔子 狐狸 松鼠 骆驼 孔雀 海豚 鲸鱼 鲨鱼 章鱼 螃蟹 乌龟 青蛙 蝴蝶 蜜蜂 蚂蚁
蜘蛛 蚊子 老鹰 鸽子 燕子 企鹅 恐龙 凤凰 麒麟 骏马 月亮 太阳 星星 地球 火星 彗星 银河 宇宙 卫星 火箭
飞机 轮船 汽车 火车 高铁 地铁 单车 卡车 坦克 潜艇 钢琴 吉他 笛子 二胡 喇叭 琵琶 唢呐 铃铛 口琴 雷达
电脑 手机 相机 电视 冰箱 空调 风扇 台灯 耳机 键盘 鼠标 硬盘 芯片 电池 插头 钥匙 剪刀 锤子 钉子 螺丝
绳子 镜子 梳子 雨伞 扇子 筷子 勺子 盘子 茶杯 水壶 蒸笼 菜刀 饺子 包子 面条 米饭 馒头 火锅 烧烤 豆腐
月饼 粽子 汤圆 油条 豆浆 牛奶 咖啡 奶茶 可乐 啤酒 皇帝 公主 王子 将军 士兵 骑士 忍者 海盗 巫师 侦探
医生 护士 律师 警察 厨师 农民 老师 学生 画家 歌手 演员 导演 记者 法官 小偷 间谍 杀手 和尚 道士 神仙
妖怪 鬼魂 僵尸 天使 魔鬼 龙王 仙女 精灵 巨人 矮人 城堡 宫殿 寺庙 宝塔 长城 桥梁 隧道 灯塔 高楼 广场
森林 沙漠 草原 海洋 河流 湖泊 瀑布 冰川 火山 岛屿 山峰 峡谷 洞穴 海滩 沼泽 平原 雪山 温泉 悬崖 田野
春天 夏天 秋天 冬天 早晨 黄昏 午夜 周末 假期 生日 彩虹 闪电 台风 暴雨 冰雹 雪花 云朵 钻石 黄金 珍珠
翡翠 水晶 铜钱 宝石 玉佩 戒指 项链 手表 眼镜 帽子 围巾 手套 袜子 皮鞋 裙子 领带 书包 钱包 口袋 枕头
被子 沙发 椅子 桌子 窗帘 足球 篮球 排球 网球 拳击 滑雪 游泳 赛车 象棋 围棋 扑克 麻将 骰子 风筝 陀螺
积木 气球 烟花 鞭炮 红包 春联 灯笼 花轿 心脏 眼睛 鼻子 耳朵 嘴巴 牙齿 头发 手指 骨头 血液 病毒 细菌
疫苗 药丸 绷带 毛笔 墨水 信封 邮票 地图 字典 日记 报纸 杂志 电影 音乐 舞蹈 京剧 相声 魔术 杂技 漫画
小说 国王 王后 法庭 监狱 军队 炸弹 手枪 弓箭 盾牌 宝剑 长矛 盔甲 齿轮 引擎 轮胎 网络 密码 黑客 玫瑰
荷花 菊花 梅花 竹子 松树 柳树 樱花 牡丹 种子 树叶 蘑菇 人参 蜡烛 火柴 舞台 球场 冠军 奖杯 勋章 国旗
影子 魔法 闹钟 泡泡 幽灵 面具 灯泡 雪人""".split(),
}

TEAM = {"en": {"red": "RED", "blue": "BLUE"}, "zh": {"red": "红队", "blue": "蓝队"}}
KIND = {
    "en": {"red": "RED", "blue": "BLUE", "neutral": "NEUTRAL", "assassin": "ASSASSIN"},
    "zh": {"red": "红队特工", "blue": "蓝队特工", "neutral": "中立路人", "assassin": "刺客"},
}

TEXT = {
    "en": {
        "rules": """You are playing CODENAMES with 6 players in two teams: Team Red (1 Spymaster + 2 Operatives) vs Team Blue (1 Spymaster + 2 Operatives).

RULES
- 25 words are on the board. Secretly: 9 are RED agents, 8 are BLUE agents, 7 are neutral bystanders, 1 is the ASSASSIN.
  Only the two Spymasters know which is which. Red goes first.
- On a team's turn, its Spymaster gives a clue: ONE single word (not a word on the board, not a form of one) plus a number
  = how many board words relate to it.
- The team's two Operatives discuss, then the team captain submits an ordered list of guesses (1 up to number+1 words).
  Guesses are revealed in order: a correct own-team word lets the team continue; a neutral or enemy word ends the turn;
  the ASSASSIN makes the team lose instantly.
- The first team to reveal all of its agents wins.""",
        "you_are": "YOUR IDENTITY\nYou are {label}: {role}.",
        "dealing": "Dealing roles…",
        "identity": "You are {label}: {role}. Teammates: {mates}.{extra}",
        "identity_spy": " You see the secret key on the board panel.",
        "mate_sep": ", ",
        "phase": "Turn {turn} · {team} (Red {red} left, Blue {blue} left)",
        "board_title": "Board · turn {turn}",
        "secret_key": "SECRET KEY:\n",
        "spy_state": "STATE: You are the {team} Spymaster. SECRET KEY (unrevealed): {secret}. Your team still needs: {need}.",
        "key_item": "{kind}: {words}",
        "key_sep": "; ",
        "word_sep": ", ",
        "board_label": "\nBOARD:\n",
        "err_single": "clue must be a single word",
        "err_format": "clue must be a single word",
        "err_board": "clue cannot be (or contain / be contained in) a board word",
        "err_number": "number must be 1-9",
        "task_clue": "Give a one-word clue and a number for your Operatives.",
        "reply_clue": '"<one word>"',
        "fallback_clue": "thing",
        "f_clue": "One-word clue",
        "f_number": "Number",
        "submit_clue": "Give clue",
        "kind_clue": "Clue",
        "log_clue": "[Turn {turn}] {team} Spymaster {label} clue: {clue} {number}",
        "op_state": "STATE: You are a {team} Operative. Clue: {clue} {number}.",
        "task_discuss": "Discuss with your teammate which words fit the clue (max 40 words).",
        "reply_speech": '"<public speech>"',
        "err_speech": "speech is empty",
        "fallback_speech": "Not sure, let's be careful.",
        "f_speech": "Talk to your teammate",
        "submit_speech": "Speak",
        "kind_discuss": "Discussion",
        "log_speech": '{label} ({team}): "{speech}"',
        "err_list": "guesses must be a non-empty JSON list of board words",
        "err_distinct": "guesses must be distinct unrevealed board words: {opts}",
        "err_max": "at most {n} guesses",
        "task_guess": "You are the captain this turn. Submit 1 to {n} guesses in order.",
        "reply_guess": '["word1", "word2", ...]',
        "f_guess": "Pick 1-{n} words (in click order)",
        "submit_guess": "Guess",
        "kind_guess": "Guesses",
        "result_sep": ", ",
        "log_guess": "{label} guesses: {results}",
        "reason_assassin": "{team} touched the assassin",
        "reason_all": "{team} found all their agents",
        "reason_limit": "Turn limit — fewer agents left",
        "final_board": "Final board",
    },
    "zh": {
        "rules": """你正在玩《机密代号》，6名玩家分成两队：红队（1名队长 + 2名特工）对阵蓝队（1名队长 + 2名特工）。

规则
- 桌面上有25个词，其中暗藏：9个红队特工、8个蓝队特工、7个中立路人、1个刺客。
  只有两位队长知道每个词的真实身份。红队先手。
- 轮到某队时，由该队队长给出线索：一个词（1–4个汉字，或一个英文单词）加一个数字，数字表示有几个桌面词和这条线索相关。
  线索不能是桌面上的词，也不能包含桌面上的词或被桌面上的词包含。
- 本队两名特工先讨论，再由本回合的猜词代表（两名特工轮流担任）按顺序提交猜测，可以猜 1 到「数字+1」个词。
  猜测按顺序翻开：翻到本队特工可以继续猜；翻到中立路人或对方特工，本回合立即结束；翻到刺客，本队直接落败。
- 先翻出本队全部特工的一方获胜。""",
        "you_are": "你的身份\n你是{label}：{role}。",
        "dealing": "正在发身份牌…",
        "identity": "你是{label}：{role}。队友：{mates}。{extra}",
        "identity_spy": "你可以在桌面面板上看到秘密答案。",
        "mate_sep": "、",
        "phase": "第{turn}回合 · {team}行动（红队还剩{red}个，蓝队还剩{blue}个）",
        "board_title": "第{turn}回合 · 桌面",
        "secret_key": "秘密答案：\n",
        "spy_state": "状态：你是{team}队长。秘密答案（尚未翻开的词）：{secret}。你的队伍还需要找出：{need}。",
        "key_item": "{kind}：{words}",
        "key_sep": "；",
        "word_sep": "、",
        "board_label": "\n桌面（带色块的词已经翻开）：\n",
        "err_single": "线索必须是一个词，不能包含空格",
        "err_format": "线索必须是1到4个汉字，或者一个英文单词",
        "err_board": "线索不能是桌面上的词，也不能包含桌面词或被桌面词包含",
        "err_number": "number 必须是1到9之间的整数",
        "task_clue": "给你的特工们一条线索：一个词（1–4个汉字）加一个数字。",
        "reply_clue": '"<一个词，1–4个汉字>"',
        "fallback_clue": "东西",
        "f_clue": "线索（一个词）",
        "f_number": "数字",
        "submit_clue": "给出线索",
        "kind_clue": "线索",
        "log_clue": "[第{turn}回合] {team}队长 {label} 给出线索：{clue} {number}",
        "op_state": "状态：你是{team}特工。线索：{clue} {number}。",
        "task_discuss": "和队友讨论哪些词符合这条线索（不超过60字）。",
        "reply_speech": '"<公开发言，不超过60字>"',
        "err_speech": "发言不能为空",
        "fallback_speech": "我也拿不准，咱们稳一点。",
        "f_speech": "和队友说点什么",
        "submit_speech": "发言",
        "kind_discuss": "讨论",
        "log_speech": "{label}（{team}）：“{speech}”",
        "err_list": "guesses 必须是由桌面词组成的非空 JSON 列表",
        "err_distinct": "猜测必须是互不重复、尚未翻开的桌面词：{opts}",
        "err_max": "最多只能猜{n}个词",
        "task_guess": "本回合由你担任猜词代表。按顺序提交 1 到 {n} 个猜测，排在前面的先翻开。",
        "reply_guess": '["词1", "词2", ...]',
        "f_guess": "选择 1–{n} 个词（按点击顺序）",
        "submit_guess": "猜词",
        "kind_guess": "猜测",
        "result_sep": "、",
        "log_guess": "{label} 的猜测：{results}",
        "reason_assassin": "{team}翻到了刺客",
        "reason_all": "{team}找齐了全部特工",
        "reason_limit": "达到回合上限——剩余特工较少的一方获胜",
        "final_board": "最终桌面",
    },
}

CJK_WORD = re.compile(r"[\u3400-\u9fff]{1,4}")
EN_WORD = re.compile(r"[a-z]+")


def _role(role: str, lang: str) -> str:
    return ROLE_ZH.get(role, role) if lang == "zh" else role


def identity(p: Player, players: list[Player], lang: str = "en") -> str:
    T = lambda k, **kw: tr(TEXT, lang, k, **kw)
    if not p.role:
        return T("dealing")
    mates = T("mate_sep").join(x.label for x in players if x.team == p.team and x is not p)
    extra = T("identity_spy") if "Spymaster" in p.role else ""
    return T("identity", label=p.label, role=_role(p.role, lang), mates=mates, extra=extra)


def rules_text(lang: str = "en") -> str:
    return tr(TEXT, lang, "rules").strip()


def _norm(w: str, lang: str = "en") -> str:
    if lang == "zh":
        return re.sub(r"[\W_]", "", str(w).lower())
    return re.sub(r"[^a-z]", "", w.lower())


async def play(ctx: GameContext, players: list[Player], rng: random.Random) -> dict:
    lang = ctx.lang
    T = lambda k, **kw: tr(TEXT, lang, k, **kw)
    zh = lang == "zh"
    TM = TEAM[lang] if lang in TEAM else TEAM["en"]
    KD = KIND[lang] if lang in KIND else KIND["en"]
    assign_roles(players, ROLES, rng)
    for p in players:
        p.team = "red" if p.role.startswith("Red") else "blue"
    words = rng.sample(WORDS.get(lang, WORDS["en"]), 25)
    kinds = ["red"] * 9 + ["blue"] * 8 + ["neutral"] * 7 + ["assassin"]
    rng.shuffle(kinds)
    key = dict(zip(words, kinds))
    revealed: dict[str, str] = {}
    systems = {
        p.seat: ctx.system(T("rules") + "\n\n" + T("you_are", label=p.label, role=_role(p.role, lang))) for p in players
    }
    log: list[str] = []
    stats = {"clues": [], "guesses": []}
    ctx.emit({"t": "setup", "key": key})
    MARK = {"red": "🟥", "blue": "🟦", "neutral": "⬜", "assassin": "💀"}

    def public_board() -> str:
        rows = []
        for i in range(0, 25, 5):
            if zh:
                rows.append(
                    "　".join((f"{MARK[revealed[w]]}{w}" if w in revealed else f"　{w}") for w in words[i : i + 5])
                )
            else:
                rows.append(
                    "  ".join((f"[{MARK[revealed[w]]}{w}]" if w in revealed else w.upper()) for w in words[i : i + 5])
                )
        return "\n".join(rows)

    def key_board() -> str:
        rows = []
        for i in range(0, 25, 5):
            if zh:
                rows.append("　".join(f"{MARK[key[w]]}{w}{'✅' if w in revealed else '　'}" for w in words[i : i + 5]))
            else:
                rows.append("  ".join(f"{MARK[key[w]]}{w}{'✓' if w in revealed else ''}" for w in words[i : i + 5]))
        return "\n".join(rows)

    def remaining(team: str) -> int:
        return sum(1 for w, k in key.items() if k == team and w not in revealed)

    def unrevealed() -> list[str]:
        return [w for w in words if w not in revealed]

    winner, reason = None, ""
    team = "red"
    captain_flip = {"red": 0, "blue": 0}
    for turn in range(1, MAX_TURNS + 1):
        spy = next(p for p in players if p.team == team and "Spymaster" in p.role)
        ops = [p for p in players if p.team == team and "Operative" in p.role]
        ctx.phase(T("phase", turn=turn, team=TM[team], red=remaining("red"), blue=remaining("blue")))
        spymasters = [p.seat for p in players if "Spymaster" in p.role]
        ctx.board(
            T("board_title", turn=turn),
            public_board(),
            private={s: T("secret_key") + key_board() for s in spymasters},
        )

        own_left = [w for w in unrevealed() if key[w] == team]
        key_desc = T("key_sep").join(
            T("key_item", kind=KD[k], words=T("word_sep").join(w for w in unrevealed() if key[w] == k))
            for k in ("red", "blue", "neutral", "assassin")
        )
        st = T("spy_state", team=TM[team], secret=key_desc, need=T("word_sep").join(own_left))
        board_set = {_norm(w, lang) for w in words}

        def v_clue(o):
            raw = str(o.get("clue", "")).strip()
            c = _norm(raw, lang)
            n = to_int(o.get("number"))
            if not c or " " in raw or (zh and re.search(r"\s", raw)):
                return T("err_single")
            if zh:
                if not (CJK_WORD.fullmatch(c) or EN_WORD.fullmatch(c)):
                    return T("err_format")
                if any(c == b or b in c or c in b for b in board_set):
                    return T("err_board")
            elif any(c == b or (len(b) >= 3 and (b in c or c in b)) for b in board_set):
                return T("err_board")
            if n is None or not (1 <= n <= 9):
                return T("err_number")
            return None

        user = ctx.prompt(
            log,
            "give_clue",
            T("task_clue"),
            {"clue": T("reply_clue"), "number": "<1-9>"},
            state=st + T("board_label") + public_board(),
        )
        o, fb = await ctx.ask(
            spy,
            systems[spy.seat],
            user,
            ("clue", "number"),
            v_clue,
            fallback=lambda: {"thought": "(fallback)", "clue": T("fallback_clue"), "number": 1},
            phase=f"t{turn}_clue",
            form=form(
                f_text("clue", T("f_clue"), 1),
                f_number("number", T("f_number"), 1, 9),
                context=st,
                submit=T("submit_clue"),
            ),
        )
        clue, number = str(o["clue"]).strip().lower(), to_int(o["number"])
        ctx.say(spy.seat, T("kind_clue"), f"{clue.upper()} · {number}", thought=clip(o.get("thought"), 80))
        log.append(T("log_clue", turn=turn, team=TM[team], label=spy.label, clue=clue.upper(), number=number))

        op_state = T("op_state", team=TM[team], clue=clue.upper(), number=number)
        for op in ops:
            user = ctx.prompt(
                log,
                "discuss",
                T("task_discuss"),
                {"speech": T("reply_speech")},
                state=op_state + T("board_label") + public_board(),
            )
            o, fb = await ctx.ask(
                op,
                systems[op.seat],
                user,
                ("speech",),
                validate=lambda o: None if str(o.get("speech", "")).strip() else T("err_speech"),
                fallback=lambda: {"thought": "(fallback)", "speech": T("fallback_speech")},
                phase=f"t{turn}_discuss",
                form=form(f_text("speech", T("f_speech"), 40), context=op_state, submit=T("submit_speech")),
            )
            sp = clip(o["speech"], 45)
            ctx.say(op.seat, T("kind_discuss"), sp, thought=clip(o.get("thought"), 80))
            log.append(T("log_speech", label=op.label, team=TM[team], speech=sp))

        captain = ops[captain_flip[team] % len(ops)]
        captain_flip[team] += 1
        opts = unrevealed()

        def v_guess(o, opts=opts, number=number):
            g = o.get("guesses")
            if not isinstance(g, list) or not g:
                return T("err_list")
            norm = [_norm(str(x), lang) for x in g]
            valid = {_norm(w, lang): w for w in opts}
            if any(x not in valid for x in norm) or len(set(norm)) != len(norm):
                return T("err_distinct", opts=T("word_sep").join(opts) if zh else opts)
            if len(norm) > number + 1:
                return T("err_max", n=number + 1)
            return None

        user = ctx.prompt(
            log,
            "guess",
            T("task_guess", n=number + 1),
            {"guesses": T("reply_guess")},
            state=op_state + T("board_label") + public_board(),
        )
        o, fb = await ctx.ask(
            captain,
            systems[captain.seat],
            user,
            ("guesses",),
            v_guess,
            fallback=lambda: {"thought": "(fallback)", "guesses": [rng.choice(opts)]},
            phase=f"t{turn}_guess",
            form=form(
                f_multi("guesses", T("f_guess", n=number + 1), opts, None, 1, number + 1),
                context=op_state,
                submit=T("submit_guess"),
            ),
        )
        valid = {_norm(w, lang): w for w in opts}
        guesses = [valid[_norm(str(x), lang)] for x in o["guesses"]]
        results = []
        correct = 0
        for g in guesses:
            k = key[g]
            revealed[g] = k
            results.append(f"{g.upper()} {MARK[k]}")
            stats["guesses"].append({"seat": captain.seat, "team": team, "word": g, "kind": k})
            if k == team:
                correct += 1
                if remaining(team) == 0:
                    break
                continue
            break
        stats["clues"].append({"seat": spy.seat, "team": team, "number": number, "correct": correct})
        ctx.act(captain.seat, T("kind_guess"), " → ".join(results), thought=clip(o.get("thought"), 80))
        log.append(T("log_guess", label=captain.label, results=T("result_sep").join(results)))

        if any(key[g] == "assassin" for g in guesses if g in revealed and revealed[g] == "assassin"):
            winner = "blue" if team == "red" else "red"
            reason = T("reason_assassin", team=TM[team])
            break
        for t in ("red", "blue"):
            if remaining(t) == 0:
                winner, reason = t, T("reason_all", team=TM[t])
        if winner:
            break
        team = "blue" if team == "red" else "red"

    if not winner:
        winner = "red" if remaining("red") < remaining("blue") else "blue"
        reason = T("reason_limit")
    ctx.board(T("final_board"), key_board())
    ctx.emit({"t": "end", "winner": winner, "reason": reason})
    return {"winner": winner, "end_reason": reason, "player_results": team_results(players, winner), "extra": stats}


def extra_stats(records: list[dict]) -> dict:
    from collections import defaultdict

    S = defaultdict(lambda: defaultdict(int))
    for rec in records:
        seats = {p["seat"]: p for p in rec["players"]}
        for p in seats.values():
            r = "spymaster" if "Spymaster" in p["role"] else "operative"
            S[p["model_name"]][f"{r}_games"] += 1
            S[p["model_name"]][f"{r}_wins"] += rec["winner"] == p["team"]
        for c in rec.get("extra", {}).get("clues", []):
            m = seats[c["seat"]]["model_name"]
            S[m]["clues"] += 1
            S[m]["clue_number"] += c["number"]
            S[m]["clue_hits"] += c["correct"]
        for g in rec.get("extra", {}).get("guesses", []):
            m = seats[g["seat"]]["model_name"]
            S[m]["guesses"] += 1
            S[m]["guess_hits"] += g["kind"] == g["team"]
            S[m]["assassin"] += g["kind"] == "assassin"
    r = lambda a, b: round(a / b, 3) if b else None
    return {
        m: {
            "spymaster_win_rate": r(s["spymaster_wins"], s["spymaster_games"]),
            "operative_win_rate": r(s["operative_wins"], s["operative_games"]),
            "avg_clue_number": round(s["clue_number"] / s["clues"], 2) if s["clues"] else None,
            "words_found_per_clue": round(s["clue_hits"] / s["clues"], 2) if s["clues"] else None,
            "guess_accuracy": r(s["guess_hits"], s["guesses"]),
            "assassin_hits": s["assassin"],
        }
        for m, s in S.items()
    }
