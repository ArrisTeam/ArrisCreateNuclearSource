# -*- coding: utf-8 -*-

URANIUM_BLOCKS = frozenset(("createnuclear:uranium", "createnuclear:flowing_uranium"))
THORIUM_BLOCKS = frozenset(("createnuclear:thorium", "createnuclear:flowing_thorium"))
NITROGEN_BLOCKS = frozenset(("createnuclear:nitrogen", "createnuclear:flowing_nitrogen"))
URANIUM, THORIUM, NITROGEN = "uranium", "thorium", "nitrogen"
KIND_OF_BLOCK = dict([(name, URANIUM) for name in URANIUM_BLOCKS] + [(name, THORIUM) for name in THORIUM_BLOCKS]
                     + [(name, NITROGEN) for name in NITROGEN_BLOCKS])
URANIUM_CONTAGION_PERIOD = 20
AIR_PERIOD = 10
WATER_POUR_FLUID = "createnuclear:nitrogen"
WATER_POUR_PERIOD = 5

LAVA_BURN_SECONDS = 15
LAVA_DAMAGE = 4.0

FREEZE_SPEED = 3
FREEZE_DECAY = 2
TICKS_TO_FREEZE = 140
FREEZE_DAMAGE = 2.0
FREEZE_DAMAGE_PERIOD = 10
FREEZE_HURTS_EXTRA = frozenset(("minecraft:blaze", "minecraft:strider", "minecraft:magma_cube"))
FREEZE_EXTRA_FACTOR = 5.0
NITROGEN_SLOWNESS = ("slowness", 2, 1)

LAVA_INTERACTIONS = {"createnuclear:uranium": ("createnuclear:autunite", "createnuclear:autunite")}


def freezeDamage(entityName):
    return FREEZE_DAMAGE * (FREEZE_EXTRA_FACTOR if entityName in FREEZE_HURTS_EXTRA else 1.0)


class OncePerTick(object):

    def __init__(self):
        self.tick = None
        self.seen = set()

    def first(self, key, tick):
        if tick != self.tick:
            self.tick = tick
            self.seen.clear()
        if key in self.seen:
            return False
        self.seen.add(key)
        return True


class Periodic(object):

    def __init__(self, period):
        self.period = period
        self.last = {}

    def due(self, entityId, tick):
        last = self.last.get(entityId)
        if last is not None and tick - last < self.period:
            return False
        self.last[entityId] = tick
        return True

    def prune(self, tick):
        for entityId, last in list(self.last.items()):
            if tick - last >= self.period:
                del self.last[entityId]


class ExitTracker(object):

    def __init__(self):
        self.last = {}

    def inside(self, entityId, tick):
        self.last[entityId] = tick

    def exited(self, tick):
        gone = sorted(entityId for entityId, last in self.last.items() if last < tick - 1)
        for entityId in gone:
            del self.last[entityId]
        return gone


class FreezeTracker(object):

    def __init__(self):
        self.entries = {}

    def inside(self, entityId, tick):
        frozen, last = self.entries.get(entityId, (0, None))
        if last == tick:
            return False
        if last is not None:
            frozen = max(0, frozen - FREEZE_DECAY * max(0, tick - last - 1))
        frozen = min(TICKS_TO_FREEZE, frozen + FREEZE_SPEED)
        self.entries[entityId] = (frozen, tick)
        return frozen >= TICKS_TO_FREEZE and tick % FREEZE_DAMAGE_PERIOD == 0

    def prune(self, tick):
        for entityId, (frozen, last) in list(self.entries.items()):
            if frozen - FREEZE_DECAY * (tick - last) <= 0:
                del self.entries[entityId]
