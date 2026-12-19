# -*- coding: utf-8 -*-

UNIFORM = "uniform"
ORE_DROPS = "ore_drops"

ORES = {
    "createnuclear:uranium_ore": ("createnuclear:raw_uranium", 3, 4, UNIFORM, 1),
    "createnuclear:deepslate_uranium_ore": ("createnuclear:raw_uranium", 3, 4, UNIFORM, 1),
    "createnuclear:lead_ore": ("createnuclear:raw_lead", 2, 4, UNIFORM, 4),
    "createnuclear:deepslate_lead_ore": ("createnuclear:raw_lead", 2, 4, UNIFORM, 4),
    "createnuclear:thorium_ore": ("createnuclear:raw_thorium", 2, 5, UNIFORM, 5),
    "createnuclear:deepslate_thorium_ore": ("createnuclear:raw_thorium", 2, 5, UNIFORM, 5),
    "createnuclear:nitrate_ore": ("createnuclear:nitrate", 1, 1, ORE_DROPS, 0),
    "createnuclear:deepslate_nitrate_ore": ("createnuclear:nitrate", 1, 1, ORE_DROPS, 0),
}

EXPERIENCE = {
    "createnuclear:uranium_ore": (1, 5),
    "createnuclear:deepslate_uranium_ore": (1, 5),
}


def droppedCount(dropName, dropped):
    return sum(int(item.get("count", 1)) for item in dropped if item and item.get("newItemName") == dropName)


def uniformBonus(level, multiplier, randint):
    if level <= 0 or multiplier <= 0:
        return 0
    return randint(0, multiplier * level)


def uniformExtra(oreName, dropped, level, randint):
    entry = ORES.get(oreName)
    if entry is None or entry[3] != UNIFORM or droppedCount(entry[0], dropped) <= 0:
        return 0
    return uniformBonus(level, entry[4], randint)


def experienceFor(oreName, dropped, randint):
    span = EXPERIENCE.get(oreName)
    if span is None or droppedCount(ORES[oreName][0], dropped) <= 0:
        return 0
    return randint(span[0], span[1])
