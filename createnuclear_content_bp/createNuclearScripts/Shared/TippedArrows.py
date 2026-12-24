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
PLAIN = "plain"
EYE_HEIGHT = 1.62
SHOT_REACH = 3.0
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


def potionOf(item):
    item = item or {}
    name = item.get("newItemName")
    return markedPotion(item.get("extraId")) if name == VANILLA_ARROW else ARROWS.get(name)


def countOf(potion, items):
    return sum(int(item.get("count") or 1) for item in items if potionOf(item) == potion)


def _bare(tag):
    return tag.get("__value__") if isinstance(tag, dict) and "__type__" in tag else tag


def customName(item):
    tag = _bare((item or {}).get("userData"))
    display = _bare(tag.get("display")) if isinstance(tag, dict) else None
    name = _bare(display.get("Name")) if isinstance(display, dict) else None
    if not name or not isinstance(name, _TEXT):
        return None
    return name if isinstance(name, str) else name.encode("utf-8")


def nameTag(name):
    return {"display": {"Name": {"__type__": 8, "__value__": name}}}


def _sameArrow(a, b):
    return a.get("newItemName") == VANILLA_ARROW == b.get("newItemName") and potionOf(a) == potionOf(b)


def lostOne(old, new):
    old, new = old or {}, new or {}
    before, after = int(old.get("count") or 0), int(new.get("count") or 0)
    if before == 1 and after == 0:
        return old.get("newItemName") == VANILLA_ARROW
    return _sameArrow(old, new) and after == before - 1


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
