# -*- coding: utf-8 -*-

from . import Fluids

ROD_ITEMS = {
    "createnuclear:uranium_rod": "fuel",
    "createnuclear:thorium_rod": "fuel",
    "createnuclear:graphite_rod": "cooler",
}
ROD_STACK = 64
ROD_CONTAINER = "createnuclear:reactor_rod_input"
ROD_SLOT = 0

FLUID_CAPACITY_SINGLE = 16000
CAPACITY_BY_SIZE = {5: 144000, 7: 448000, 9: 848000}
BUCKET_AMOUNT = 1000
EMPTY_BUCKET = "minecraft:bucket"
BUCKETS = {
    "minecraft:water_bucket": "minecraft:water",
    "createnuclear:nitrogen_bucket": "createnuclear:nitrogen",
    "createnuclear:uranium_bucket": "createnuclear:uranium",
    "createnuclear:thorium_bucket": "createnuclear:thorium",
}
FILLED_BUCKETS = dict((fluid, bucket) for bucket, fluid in BUCKETS.items())
BUCKET_UNIT = "桶"
BUCKET_SOUNDS = dict(Fluids.BUCKET_SOUNDS, **{"minecraft:water": ("bucket.empty_water", "bucket.fill_water")})
BUCKET_SOUND_VOLUME = 0.5
TANK_PITCH_CAPACITY = 8000 * 16


def bucketPitch(amountAfter, randomValue):
    pitch = min(max(1.0 - float(amountAfter) / TANK_PITCH_CAPACITY, 0.0), 1.0)
    return pitch / 1.5 + 0.5 + (randomValue - 0.5) / 4.0

FACING_INTS = {"down": 0, "up": 1, "north": 2, "south": 3, "west": 4, "east": 5}
OPPOSITE6 = {"down": "up", "up": "down", "north": "south", "south": "north", "west": "east", "east": "west"}


def outwardFacing(stateFacing):
    face = OPPOSITE6.get(stateFacing)
    return FACING_INTS[face] if face else None


def isBucket(name):
    return name in BUCKETS or name == EMPTY_BUCKET


def isRod(name):
    return name in ROD_ITEMS


def insertRods(currentName, currentCount, name, count):
    count = max(0, int(count or 0))
    if not isRod(name) or count <= 0:
        return 0, currentName, currentCount
    if currentCount > 0 and currentName != name:
        return 0, currentName, currentCount
    accepted = min(count, ROD_STACK - max(0, currentCount))
    if accepted <= 0:
        return 0, currentName, currentCount
    return accepted, name, currentCount + accepted


def takeRods(currentName, currentCount, amount):
    taken = min(max(0, int(amount or 0)), max(0, currentCount))
    left = currentCount - taken
    return taken, (currentName if left > 0 else ""), left


def splitCapacity(total, count):
    if count <= 0:
        return []
    base, remainder = divmod(int(total), count)
    return [base + (1 if index < remainder else 0) for index in range(count)]


def fluidSpace(fluid, amount, capacity, incoming):
    if amount > 0 and fluid and fluid != incoming:
        return 0
    return max(0, int(capacity) - max(0, int(amount)))
