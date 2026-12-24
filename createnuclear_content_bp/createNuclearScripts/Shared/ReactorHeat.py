# -*- coding: utf-8 -*-

import math

from . import ReactorBlueprint

FUEL, COOLER = "fuel", "cooler"


class RodType(tuple):
    __slots__ = ()

    def __new__(cls, base, proximity, timer, ratio, kind):
        return tuple.__new__(cls, (base, proximity, timer, ratio, kind))

    base = property(lambda self: tuple.__getitem__(self, 0))
    proximity = property(lambda self: tuple.__getitem__(self, 1))
    timer = property(lambda self: tuple.__getitem__(self, 2))
    ratio = property(lambda self: tuple.__getitem__(self, 3))
    kind = property(lambda self: tuple.__getitem__(self, 4))


class FluidType(tuple):
    __slots__ = ()

    def __new__(cls, max_heat, efficiency):
        return tuple.__new__(cls, (max_heat, efficiency))

    max_heat = property(lambda self: tuple.__getitem__(self, 0))
    efficiency = property(lambda self: tuple.__getitem__(self, 1))


ROD_TYPES = {
    "createnuclear:uranium_rod": RodType(64, 32.0, 3600, 2, FUEL),
    "createnuclear:thorium_rod": RodType(16, 8.0, 3600, 1, FUEL),
    "createnuclear:graphite_rod": RodType(-32, -0.25, 3600, 1, COOLER),
}
FLUID_TYPES = {
    "minecraft:water": FluidType(2048, 1000),
    "createnuclear:nitrogen": FluidType(8196, 100),
}
FALLBACK_FLUID = FluidType(-1, -1)
_FLUID_RANK = {"minecraft:water": 0, "createnuclear:uranium": 1}
LIQUID_TIMER = 3600
FLUID_DIVISORS = {5: 40, 7: 147, 9: 360}
TARGET_RATIO = 6
OVERFLOW_LIMIT = 30
DANGER_BY_SIZE = {5: 256, 7: 1024, 9: 4096}
NONE, SAFETY, CAUTION, WARNING, DANGER = "none", "safety", "caution", "warning", "danger"
EXPLOSION_TICKS = 300
CRITICAL_SECONDS = 10
RPM_DIVIDER = 32
CHECK_PATTERN_PERIOD = 20


def fluidType(fluid):
    if not fluid:
        return None
    return FLUID_TYPES.get(fluid, FALLBACK_FLUID)


def coolantOf(fluids):
    return min(fluids, key=lambda fluid: _FLUID_RANK.get(fluid, 2)) if fluids else None


def heatLevel(heat, size):
    if heat < 0:
        return NONE
    danger = DANGER_BY_SIZE.get(size, DANGER_BY_SIZE[5])
    caution, warning = int(danger * 0.75), int(danger * 0.90)
    if 0 < heat < caution:
        return SAFETY
    if caution <= heat < warning:
        return CAUTION
    if warning <= heat <= danger:
        return WARNING
    if heat > danger:
        return DANGER
    return NONE


def isDanger(heat, size):
    return heatLevel(heat, size) == DANGER


def actualRods(pattern, available):
    left = dict(available)
    rods = {}
    for slot in range(ReactorBlueprint.SLOT_COUNT):
        item = ReactorBlueprint.itemAt(pattern, slot)
        if item and left.get(item, 0) > 0:
            left[item] -= 1
            rods[slot] = item
    return rods


_CACHE_LIMIT = 256
_rodHeat = {}
_balances = {}


def _cacheKey(pattern, available):
    return pattern, tuple(sorted(available.items()))


def _remember(cache, key, value):
    if len(cache) >= _CACHE_LIMIT:
        cache.clear()
    cache[key] = value
    return value


def computeHeat(pattern, available, overHeat):
    key = _cacheKey(pattern, available)
    heat = _rodHeat.get(key)
    if heat is None:
        heat = _remember(_rodHeat, key, _rodsHeat(pattern, available))
    return int(max(0.0, heat + overHeat))


def _rodsHeat(pattern, available):
    rods = actualRods(pattern, available)
    heat = 0.0
    for slot, item in rods.items():
        rod = ROD_TYPES.get(item)
        if rod is None:
            continue
        heat += rod.base
        for neighbor in ReactorBlueprint.NEIGHBORS[slot]:
            other = ROD_TYPES.get(rods.get(neighbor))
            if other is None:
                continue
            if rod.kind == FUEL and other.kind == FUEL:
                heat += rod.proximity
            elif rod.kind == COOLER and other.kind == FUEL:
                heat += other.base * rod.proximity
    return heat


def heatBalance(pattern, available):
    key = _cacheKey(pattern, available)
    balance = _balances.get(key)
    if balance is None:
        balance = _remember(_balances, key, _heatBalance(pattern, available))
    return balance


def _heatBalance(pattern, available):
    heatPoints = coolingPoints = 0
    for item, required in ReactorBlueprint.itemCounts(pattern).items():
        rod = ROD_TYPES.get(item)
        use = min(required, available.get(item, 0))
        if rod is None or use <= 0:
            continue
        if rod.kind == FUEL:
            heatPoints += rod.ratio * use
        else:
            coolingPoints += rod.ratio * use
    return heatPoints, coolingPoints


def overheating(balance):
    heatPoints, coolingPoints = balance
    if coolingPoints == 0:
        return heatPoints > 0
    return float(heatPoints) / coolingPoints > TARGET_RATIO


def canRun(pattern, available, fluidInputCount, assembled):
    if not pattern or fluidInputCount <= 0 or not assembled:
        return False
    hasFuel = False
    for item in ReactorBlueprint.itemCounts(pattern):
        rod = ROD_TYPES.get(item)
        if rod is not None and rod.kind == FUEL:
            hasFuel = True
            if available.get(item, 0) <= 0:
                return False
    return hasFuel


def allAvailable(pattern, available):
    return all(available.get(item, 0) >= count for item, count in ReactorBlueprint.itemCounts(pattern).items())


def fluidPerTick(fluid, size):
    amount = float(fluid.efficiency)
    divisor = FLUID_DIVISORS.get(size)
    if divisor:
        amount /= LIQUID_TIMER / float(divisor)
    return amount


def explosionSize(size, fuelCount):
    return min(10.0, max(1.0, 1.5 + math.sqrt(fuelCount) * 0.3 * (size / 5.0)))


def outputSpeeds(heat, count):
    if count <= 0:
        return []
    base, remainder = divmod(max(0, int(heat)) // RPM_DIVIDER, count)
    return [base + (1 if index < remainder else 0) for index in range(count)]


class OverheatController(object):

    def __init__(self):
        self.timer = 0
        self.limiter = OVERFLOW_LIMIT
        self.overHeat = 0.0

    def update(self, balance, currentHeat, fluidAmount, fluid):
        efficiency = fluid.efficiency if fluid is not None else -1
        exceeds = fluid is not None and abs(currentHeat) > fluid.max_heat
        fluidMalus = efficiency == -1 or fluidAmount < efficiency or exceeds
        malus = (1 if overheating(balance) else 0) + (1 if fluidMalus else 0)
        if malus > 0:
            self.timer += 1
            if self.timer >= self.limiter:
                self.overHeat += malus
                self.timer = 0
                self.limiter = max(2, self.limiter - malus)
        else:
            self.timer = 0
            self.limiter = OVERFLOW_LIMIT
            self.overHeat = self.overHeat - 2 if self.overHeat > 0 else 0.0


def _rodCounts(pattern):
    return dict((item, count) for item, count in ReactorBlueprint.itemCounts(pattern).items() if item in ROD_TYPES)


def _timerTicks(item, count):
    return max(1, max(1, ROD_TYPES[item].timer) // max(1, count))


class ConsumptionCycle(object):

    def __init__(self):
        self.timers = []
        self.snapshot = {}

    def start(self, pattern):
        counts = _rodCounts(pattern)
        self.timers = [[item, _timerTicks(item, count), _timerTicks(item, count), count]
                       for item, count in sorted(counts.items())]
        self.snapshot = counts

    def reset(self, pattern):
        counts = _rodCounts(pattern)
        existing = dict((timer[0], timer) for timer in self.timers)
        updated = []
        for item, count in sorted(counts.items()):
            ticks = _timerTicks(item, count)
            timer = existing.get(item) or [item, ticks, ticks, count]
            timer[1], timer[2], timer[3] = ticks, ticks, count
            updated.append(timer)
        self.timers = updated
        self.snapshot = counts

    def tick(self):
        consumed = []
        for timer in list(self.timers):
            if timer[1] > 0:
                timer[1] -= 1
            if timer[1] <= 0:
                consumed.append(timer[0])
                if timer[3] > 1:
                    timer[1] = timer[2]
                else:
                    self.timers.remove(timer)
        return consumed

    def update(self, pattern, checkPattern):
        if not self.timers and pattern:
            self.start(pattern)
        if not self.timers:
            return []
        if checkPattern and _rodCounts(pattern) != self.snapshot:
            self.reset(pattern)
        return self.tick()

    def encode(self):
        timers = ";".join("%s,%d,%d,%d" % tuple(timer) for timer in self.timers)
        snapshot = ",".join("%s=%d" % pair for pair in sorted(self.snapshot.items()))
        return timers + "|" + snapshot

    @classmethod
    def decode(cls, text):
        cycle = cls()
        timersText, _sep, snapshotText = (text or "").partition("|")
        for part in timersText.split(";"):
            fields = part.split(",")
            if len(fields) == 4 and fields[0] in ROD_TYPES:
                try:
                    cycle.timers.append([fields[0]] + [int(value) for value in fields[1:]])
                except ValueError:
                    continue
        for part in snapshotText.split(","):
            item, _sep, count = part.partition("=")
            if item in ROD_TYPES and count.isdigit():
                cycle.snapshot[item] = int(count)
        return cycle


class MeltdownMonitor(object):

    CRITICAL, EXPLODE = "critical", "explode"

    def __init__(self):
        self.countdown = 0

    def tick(self, danger, gameTick):
        if not danger:
            wasCounting = self.countdown > 0
            self.countdown = 0
            return NONE, (("stabilized", "green", None) if wasCounting else None)
        self.countdown += 1
        secondsLeft = (EXPLOSION_TICKS - self.countdown) // 20
        notice = None
        if 0 < secondsLeft <= CRITICAL_SECONDS:
            notice = ("meltdown_in", "white" if (gameTick // 5) % 2 == 0 else "red", secondsLeft)
        elif secondsLeft > CRITICAL_SECONDS and self.countdown % 20 == 0:
            notice = ("overheating", "dark_red", None)
        if self.countdown >= EXPLOSION_TICKS:
            return self.EXPLODE, notice
        return self.CRITICAL, notice
