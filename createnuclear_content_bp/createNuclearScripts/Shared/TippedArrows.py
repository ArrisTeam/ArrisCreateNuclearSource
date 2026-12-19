# -*- coding: utf-8 -*-

from collections import OrderedDict

from . import Potions

NAMESPACE = "createnuclear"
VANILLA_ARROW = "minecraft:arrow"
LAUNCHERS = ("minecraft:bow", "minecraft:crossbow")
MARK_PREFIX = "createnuclear:tipped_arrow/"
EFFECT_DIVISOR = 8
RECIPE_COUNT = 8
ARROW_KEY = "createnuclear:tipped_arrow"
TRAIL_RPC = "CreateNuclearTippedArrowShot"
TRAIL_RATE = 10
_TEXT = (str, type(u""))


def arrowName(potion):
    return "tipped_arrow_" + potion


def itemName(potion):
    return "%s:%s" % (NAMESPACE, arrowName(potion))


ARROWS = OrderedDict((itemName(potion), potion) for potion in Potions.POTIONS)


def mark(potion):
    return MARK_PREFIX + potion


def markedPotion(extraId):
    if not extraId or not extraId.startswith(MARK_PREFIX):
        return None
    potion = extraId[len(MARK_PREFIX):]
    return potion if potion in Potions.POTIONS else None


def effectTicks(ticks):
    return max(ticks // EFFECT_DIVISOR, 1)


def tooltipTicks(ticks):
    return ticks // EFFECT_DIVISOR


def firstAmmo(offhand, inventory):
    if (offhand or {}).get("newItemName") == VANILLA_ARROW:
        return ("offhand", 0, offhand)
    for slot, item in enumerate(inventory or ()):
        if (item or {}).get("newItemName") == VANILLA_ARROW:
            return ("inventory", slot, item)
    return None


def chargedPotion(crossbow):
    charged = ((crossbow or {}).get("userData") or {}).get("chargedItem") or {}
    extra = (charged.get("tag") or {}).get("ItemExtraID")
    if isinstance(extra, dict):
        extra = extra.get("__value__")
    return markedPotion(str(extra)) if isinstance(extra, _TEXT) else None


def converted(item, toVanilla):
    if not item:
        return None
    name = item.get("newItemName")
    if toVanilla and name in ARROWS:
        return (ARROWS[name], True)
    if not toVanilla and name == VANILLA_ARROW:
        potion = markedPotion(item.get("extraId"))
        if potion:
            return (potion, False)
    return None
