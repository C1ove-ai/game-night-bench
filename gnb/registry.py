from . import avalon, codenames, just_one, liars_dice, poker, punchline, split_steal, spyfall, undercover, werewolf

GAMES = {
    m.KEY: m
    for m in (undercover, avalon, werewolf, spyfall, liars_dice, poker, codenames, just_one, punchline, split_steal)
}
TABLE_SIZE = 6


def roles_for(key: str) -> list[str]:
    roles = GAMES[key].ROLES
    return roles[:] if roles else [""] * TABLE_SIZE


def catalog() -> list[dict]:
    return [{"key": m.KEY, "title": m.TITLE, "emoji": m.EMOJI, "blurb": m.BLURB} for m in GAMES.values()]
