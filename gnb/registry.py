from . import avalon, codenames, just_one, liars_dice, poker, punchline, split_steal, spyfall, undercover, werewolf

GAMES = {
    m.KEY: m
    for m in (undercover, avalon, werewolf, spyfall, liars_dice, poker, codenames, just_one, punchline, split_steal)
}
TABLE_SIZE = 6
LANGS = ("en", "zh")


def roles_for(key: str) -> list[str]:
    roles = GAMES[key].ROLES
    return roles[:] if roles else [""] * TABLE_SIZE


def title(m, lang: str = "en") -> str:
    return getattr(m, "TITLE_ZH", m.TITLE) if lang == "zh" else m.TITLE


def blurb(m, lang: str = "en") -> str:
    return getattr(m, "BLURB_ZH", m.BLURB) if lang == "zh" else m.BLURB


def catalog(lang: str = "en") -> list[dict]:
    return [{"key": m.KEY, "title": title(m, lang), "emoji": m.EMOJI, "blurb": blurb(m, lang)} for m in GAMES.values()]
