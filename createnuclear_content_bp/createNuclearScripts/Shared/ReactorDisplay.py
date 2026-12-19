# -*- coding: utf-8 -*-

LEVEL_COLORS = {"none": "gray", "safety": "green", "caution": "yellow", "warning": "gold", "danger": "red"}
HEAT_LEVELS = ("none", "safety", "caution", "warning", "danger")
BAR_LENGTH = 5
BAR_FULL, BAR_EMPTY = u"\u2588", u"\u2592"


def encode(items, fluids, capacity):
    itemText = ",".join("%s=%d" % pair for pair in sorted(items.items()) if pair[1] > 0)
    fluidText = ",".join("%s=%d" % pair for pair in sorted(fluids.items()) if pair[1] > 0)
    return "%s|%s|%d" % (itemText, fluidText, max(0, int(capacity)))


def _pairs(text):
    out = []
    for part in (text or "").split(","):
        name, _sep, count = part.partition("=")
        if name and count.isdigit():
            out.append((name, int(count)))
    return out


def decode(text):
    parts = (text or "").split("|")
    if len(parts) != 3:
        return [], [], 0
    capacity = int(parts[2]) if parts[2].isdigit() else 0
    return _pairs(parts[0]), _pairs(parts[1]), capacity


def fillRatio(amount, capacity):
    ratio = float(amount) / capacity if capacity > 0 else 0.0
    return 1.0 if ratio >= 0.99 else ratio


def fillPercent(amount, capacity):
    return int(fillRatio(amount, capacity) * 100 + 0.5)


def fillBars(amount, capacity):
    return int(fillRatio(amount, capacity) * BAR_LENGTH + 0.5)


def heatBars(level):
    return HEAT_LEVELS.index(level) + 1 if level in HEAT_LEVELS else 1


def progressBar(filled):
    filled = max(0, min(BAR_LENGTH, int(filled)))
    bar = BAR_FULL * filled + BAR_EMPTY * (BAR_LENGTH - filled)
    return bar if isinstance(bar, str) else bar.encode("utf-8")


def fluidLangKey(fluid):
    if fluid.startswith("minecraft:"):
        fluid = fluid.split(":", 1)[1]
    return "tile.%s.name" % fluid
