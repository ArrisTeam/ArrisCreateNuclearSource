# -*- coding: utf-8 -*-

import json
from collections import OrderedDict

from .ReactorInputs import ROD_ITEMS

BLUEPRINT = "createnuclear:reactor_blueprint_item"
PATTERN_KEY = "createnuclear:pattern"
EMPTY = "."
CODES = OrderedDict([("u", "createnuclear:uranium_rod"), ("t", "createnuclear:thorium_rod"),
                     ("g", "createnuclear:graphite_rod")])
CODE_OF = dict((item, code) for code, item in CODES.items())
USERDATA_STRING = 8
SCREEN_TITLE = "reactor.item.gui.name"

_ = None
GRID = (
    (_, _, _, 0, 1, 2, _, _, _),
    (_, _, 3, 4, 5, 6, 7, _, _),
    (_, 8, 9, 10, 11, 12, 13, 14, _),
    (15, 16, 17, 18, 19, 20, 21, 22, 23),
    (24, 25, 26, 27, 28, 29, 30, 31, 32),
    (33, 34, 35, 36, 37, 38, 39, 40, 41),
    (_, 42, 43, 44, 45, 46, 47, 48, _),
    (_, _, 49, 50, 51, 52, 53, _, _),
    (_, _, _, 54, 55, 56, _, _, _),
)
del _
SLOT_COUNT = 57
CELLS = tuple(cell for _slot, cell in sorted((slot, (row, col)) for row, line in enumerate(GRID)
                                             for col, slot in enumerate(line) if slot is not None))


def _neighbors():
    out = {}
    for slot, (row, col) in enumerate(CELLS):
        found = []
        for dRow, dCol in ((1, 0), (-1, 0), (0, 1), (0, -1)):
            r, c = row + dRow, col + dCol
            if 0 <= r < len(GRID) and 0 <= c < len(GRID[r]) and GRID[r][c] is not None:
                found.append(GRID[r][c])
        out[slot] = tuple(found)
    return out


NEIGHBORS = _neighbors()


def emptyPattern():
    return EMPTY * SLOT_COUNT


def normalize(text):
    if not isinstance(text, (str, type(u""))) or len(text) != SLOT_COUNT:
        return None
    for char in text:
        if char != EMPTY and char not in CODES:
            return None
    return str(text)


def itemAt(pattern, slot):
    return CODES.get(pattern[slot])


_COUNT_CACHE_LIMIT = 256
_itemCounts = {}


def itemCounts(pattern):
    cached = _itemCounts.get(pattern)
    if cached is None:
        cached = {}
        for char in pattern:
            item = CODES.get(char)
            if item:
                cached[item] = cached.get(item, 0) + 1
        if len(_itemCounts) >= _COUNT_CACHE_LIMIT:
            _itemCounts.clear()
        _itemCounts[pattern] = cached
    return dict(cached)


def counts(pattern):
    fuel = cooler = 0
    for item, count in itemCounts(pattern).items():
        if ROD_ITEMS.get(item) == "fuel":
            fuel += count
        elif ROD_ITEMS.get(item) == "cooler":
            cooler += count
    return fuel, cooler


def hasRods(pattern):
    return bool(pattern) and sum(counts(pattern)) > 0


def patternOf(userData):
    entry = (userData or {}).get(PATTERN_KEY)
    value = entry.get("__value__") if isinstance(entry, dict) else None
    return normalize(value) or emptyPattern()


def withPattern(userData, pattern):
    out = dict(userData or {})
    out[PATTERN_KEY] = {"__type__": USERDATA_STRING, "__value__": pattern}
    return out


def cellsOf(userData):
    return [CODES.get(code) for code in patternOf(userData)]


def withCells(userData, cells):
    pattern = "".join(CODE_OF.get(name, EMPTY) for name in cells)
    return withPattern(userData, normalize(pattern) or patternOf(userData))


def _engineText(value):
    if isinstance(value, dict):
        return dict((_engineText(key), _engineText(item)) for key, item in value.items())
    if isinstance(value, list):
        return [_engineText(item) for item in value]
    return value if isinstance(value, str) or not isinstance(value, type(u"")) else value.encode("utf-8")


def itemData(item):
    kept = dict((key, item[key]) for key in ("extraId", "customTips") if item.get(key))
    userData = dict((key, value) for key, value in (item.get("userData") or {}).items() if key != PATTERN_KEY)
    if userData:
        kept["userData"] = userData
    try:
        return json.dumps(kept, sort_keys=True) if kept else ""
    except (TypeError, ValueError):
        return ""


def blueprintItem(pattern, data=""):
    try:
        item = _engineText(json.loads(data)) if data else {}
    except ValueError:
        item = {}
    if not isinstance(item, dict):
        item = {}
    item.update({"newItemName": BLUEPRINT, "newAuxValue": 0, "count": 1, "userData": withPattern(item.get("userData"), pattern)})
    return item
