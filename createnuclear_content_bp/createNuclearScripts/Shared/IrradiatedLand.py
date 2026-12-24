# -*- coding: utf-8 -*-

import struct

BIOME = "createnuclear:irradiated_land"
BIOME_NAME = "irradiated_land"
DOSE = 25.0
GRASS, FOLIAGE = 0x8C8F5B, 0x565E3E
CENTER_ABOVE = 5
RADIUS_PER_SIZE = 30
CELL = 4
CHUNK = 16
EXTRACTOR = "createnuclear:biome_irradiation_extractor"
MAX_CHARGE = 8
_FLOAT = struct.Struct("f")


def center(controllerPos):
    x, y, z = controllerPos
    return (int(x), int(y) + CENTER_ABOVE, int(z))


def _single(value):
    return _FLOAT.unpack(_FLOAT.pack(value))[0]


def radiusOf(size):
    return int(_single(_single(size) * RADIUS_PER_SIZE))


def chunkRange(centerPos, radius):
    x, _, z = centerPos
    return [(cx, cz) for cz in range((z - radius) >> 4, (z + radius) >> 4)
            for cx in range((x - radius) >> 4, (x + radius) >> 4)]


def cellsIn(chunkPos, centerPos, radius):
    cx, cz = chunkPos
    x, _, z = centerPos
    limit = radius * radius
    return [(bx, bz) for bz in range(cz * CHUNK, cz * CHUNK + CHUNK, CELL)
            for bx in range(cx * CHUNK, cx * CHUNK + CHUNK, CELL)
            if (bx - x) * (bx - x) + (bz - z) * (bz - z) <= limit]


def covers(pos, centerPos, radius):
    dx, dz = (int(pos[0]) & ~(CELL - 1)) - centerPos[0], (int(pos[2]) & ~(CELL - 1)) - centerPos[2]
    return dx * dx + dz * dz <= radius * radius


def nearFirst(chunks, centerPos):
    x, _, z = centerPos
    half = CHUNK // 2
    return sorted(chunks, key=lambda chunk: ((chunk[0] * CHUNK + half - x) ** 2 + (chunk[1] * CHUNK + half - z) ** 2, chunk))


def phaseOf(chunkPos, phases):
    return (chunkPos[0] + 7 * chunkPos[1]) % phases


def chunkOf(x, z):
    return (int(x) >> 4, int(z) >> 4)


def chunkKey(chunkPos):
    return "%d,%d" % tuple(chunkPos)


def cellKey(cell):
    return "%d,%d" % tuple(cell)


def parseKey(key):
    x, z = key.split(",")
    return (int(x), int(z))


def runs(names):
    result = []
    for index, name in enumerate(names):
        if not result or result[-1][1] != name:
            result.append([index, name])
    return result


def spans(record, minY, maxY):
    result = []
    for i, (index, name) in enumerate(record):
        end = minY + record[i + 1][0] * CELL - 1 if i + 1 < len(record) else maxY
        result.append((minY + index * CELL, end, name))
    return result


def settableName(name):
    return BIOME if name == BIOME_NAME else name


def addCharge(charge):
    return max(0, min(MAX_CHARGE, int(charge) + 1))

