# -*- coding: utf-8 -*-

from .ReactorHeat import DANGER_BY_SIZE
from .ReactorInputs import CAPACITY_BY_SIZE, FLUID_CAPACITY_SINGLE

TEXTS = {
    "display_source.heat": u"反应堆热量",
    "display_source.liquid_level": u"反应堆液位",
    "display_source.fuel": u"反应堆燃料",
    "display_source.cooler": u"反应堆冷却",
    "display_source.size": u"反应堆规模",
    "display_source.reactor_summary": u"反应堆总览",
    "display_source.reactor.heat": u"热量：",
    "display_source.reactor.fluid": u"流体：",
    "display_source.reactor.fuel": u"燃料：",
    "display_source.reactor.cooler": u"冷却：",
    "display_source.reactor.size": u"规模：",
    "display_source.reactor.status": u"状态：",
    "display_source.reactor.active": u"运行中",
    "display_source.reactor.idle": u"待机",
    "display_source.reactor.size.small": u"小型",
    "display_source.reactor.size.medium": u"中型",
    "display_source.reactor.size.large": u"大型",
    "display_source.reactor.mode.normal": u"常规",
    "display_source.reactor.mode.value": u"数值",
    "display_source.reactor.mode.percent": u"百分比",
    "display_source.reactor.mode.gauge": u"进度条",
    "display_source.reactor.not_enough_space": u"空间不足，",
    "display_source.reactor.for_reactor_status": u"放不下反应堆状态",
    "display_source.reactor.not_enabled_reactor": u"这座反应堆没有数据，",
    "display_source.reactor.reactor_structure_invalid": u"反应堆结构不完整",
    "display_source.reactor.no_controller": u"找不到反应堆控制器",
    "generic.unit.fluid.value": u"mB",
}
MAX_FUEL = 64
MAX_COOLER = 64
STAT_MODES = ("value", "percent", "gauge")
SUMMARY_MODES = ("normal", "value", "percent", "gauge")
SUMMARY_ROWS = ("status", "size", "fuel", "cooler", "fluid", "heat")
FULL_BLOCK, MEDIUM_SHADE = u"█", u"▒"
STAT_GAUGE_WIDTH = 6
WIDE_TARGET_COLUMNS = 80


def text(key):
    return TEXTS[key]


def maxHeat(size):
    return DANGER_BY_SIZE.get(size, DANGER_BY_SIZE[5])


def fluidCapacity(size):
    return CAPACITY_BY_SIZE.get(size, FLUID_CAPACITY_SINGLE)


def tier(size):
    return 1 if size <= 5 else 2 if size <= 7 else 3


def gauge(current, maximum, width):
    ratio = min(1.0, max(0.0, float(current) / maximum)) if maximum > 0 else 0.0
    filled = int(ratio * width)
    return FULL_BLOCK * filled + MEDIUM_SHADE * max(0, width - filled)


def percent(current, maximum):
    return u"%d%%" % (int(current) * 100 // maximum if maximum > 0 else 0)


def statLine(labelKey, value, maximum, mode, unit=None):
    label = text(labelKey) + u" "
    if mode == 1:
        return label + percent(value, maximum)
    if mode == 2:
        return label + gauge(value, maximum, STAT_GAUGE_WIDTH)
    return label + u"%d" % value + (unit or u"")


def sizeLine(size, mode):
    level = tier(size)
    label = text("display_source.reactor.size") + u" "
    if mode == 1:
        return label + u"%d%%" % (level * 100 // 3)
    if mode == 2:
        return label + FULL_BLOCK * level + MEDIUM_SHADE * (3 - level)
    return label + text("display_source.reactor.size." + ("small", "medium", "large")[level - 1])


def _value(current, maximum, mode, gaugeOnNormal, width):
    if mode == 3 or (mode == 0 and gaugeOnNormal):
        return gauge(current, maximum, width)
    if mode == 2:
        return percent(current, maximum)
    return u"%d" % current


def _fluid(current, maximum, mode, width):
    if mode in (0, 3):
        return gauge(current, maximum, width)
    if mode == 2:
        return percent(current, maximum)
    return u"%d %s" % (current, text("generic.unit.fluid.value"))


def labelWidth():
    return max(len(text("display_source.reactor." + key)) for key in SUMMARY_ROWS)


def summaryRows(active, size, fuel, cooler, fluid, heat, mode, width):
    pad = labelWidth()

    def label(key):
        name = text("display_source.reactor." + key)
        return u" " * (pad - len(name)) + name + u" "

    values = [
        text("display_source.reactor." + ("active" if active else "idle")),
        text("display_source.reactor.size." + ("small", "medium", "large")[tier(size) - 1]),
        _value(fuel, MAX_FUEL, mode, False, width),
        _value(cooler, MAX_COOLER, mode, False, width),
        _fluid(fluid, fluidCapacity(size), mode, width),
        _value(heat, maxHeat(size), mode, True, width),
    ]
    return list(zip([label(key) for key in SUMMARY_ROWS], values))


def notEnabledLines():
    return [text("display_source.reactor.not_enabled_reactor"), text("display_source.reactor.reactor_structure_invalid")]


def notEnoughSpaceLines(rows):
    first, second = text("display_source.reactor.not_enough_space"), text("display_source.reactor.for_reactor_status")
    return [first + second] if rows < 2 else [first, second]
