# -*- coding: utf-8 -*-

SLOTS = ("helmet", "chestplate", "leggings", "boots")
COLORS = ("white", "orange", "magenta", "light_blue", "yellow", "lime", "pink", "gray", "light_gray", "cyan", "purple",
          "blue", "brown", "green", "red", "black")
DEFAULT = "default"
NAMESPACE = "createnuclear"


def pieceName(slot, color=DEFAULT):
    return "%s_anti_radiation_%s" % (color, slot)


def pieceId(slot, color=DEFAULT):
    return "%s:%s" % (NAMESPACE, pieceName(slot, color))


PIECES = dict((pieceId(slot, color), (slot, color)) for slot in SLOTS for color in (DEFAULT,) + COLORS)
HELMETS = frozenset(name for name, (slot, _color) in PIECES.items() if slot == "helmet")


def canonical(name):
    piece = PIECES.get(name)
    return pieceId(piece[0]) if piece else name


def isDyed(name):
    piece = PIECES.get(name)
    return bool(piece) and piece[1] != DEFAULT


REPAIR_ITEM = "createnuclear:lead_ingot"


SKIN_LAYERS = (
    ("helmet", "slot.armor.head", ("hat",)),
    ("chestplate", "slot.armor.chest", ("jacket", "leftSleeve", "rightSleeve")),
    ("leggings", "slot.armor.legs", ("leftPants", "rightPants")),
)


def wearingQuery(slot, slotName):
    names = ", ".join("'%s'" % pieceId(slot, color) for color in (DEFAULT,) + COLORS)
    return "query.is_item_name_any('%s', 0, %s)" % (slotName, names)


def anyWearingQuery():
    return " || ".join(wearingQuery(slot, slotName) for slot, slotName, _bones in SKIN_LAYERS)
