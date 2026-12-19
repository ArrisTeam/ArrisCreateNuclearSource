# -*- coding: utf-8 -*-

import math

from ..CreateSDK.Log import diagnostic
from ..QuModLibs.Server import levelId, serverApi
from ..Shared import IrradiatedLand
from .NuclearExplosion import HEIGHTS

compFactory = serverApi.GetEngineCompFactory()
SAVE_KEY = "createnuclear:irradiated_zones"
DOSE = IrradiatedLand.DOSE
_zones = {}


def register(_ctx):
    _zones.clear()
    for dimension, chunks in (compFactory.CreateExtraData(levelId).GetExtraData(SAVE_KEY) or {}).items():
        try:
            _zones[int(dimension)] = dict(chunks)
        except (TypeError, ValueError):
            diagnostic("irradiated zones record unreadable: %r" % (dimension,))


def _save():
    record = dict((str(dimension), chunks) for dimension, chunks in _zones.items() if chunks)
    compFactory.CreateExtraData(levelId).SetExtraData(SAVE_KEY, record)


def _heights(dimensionId):
    return HEIGHTS.get(dimensionId, HEIGHTS[0])


def _column(biome, cell, dimensionId):
    minY, maxY = _heights(dimensionId)
    return [biome.GetBiomeName((cell[0], y, cell[1]), dimensionId) for y in range(minY, maxY + 1, IrradiatedLand.CELL)]


def _materialize(biome, chunkPos, dimensionId):
    maxY = _heights(dimensionId)[1]
    x0, z0 = chunkPos[0] * IrradiatedLand.CHUNK, chunkPos[1] * IrradiatedLand.CHUNK
    tops = [((x, z), str(IrradiatedLand.settableName(biome.GetBiomeName((x, maxY, z), dimensionId))))
            for z in range(z0, z0 + IrradiatedLand.CHUNK, IrradiatedLand.CELL)
            for x in range(x0, x0 + IrradiatedLand.CHUNK, IrradiatedLand.CELL)]
    biome.SetBiomeByPos((x0, maxY, z0), tops[0][1], dimensionId)
    bottom = maxY - IrradiatedLand.CHUNK + 1
    for (x, z), name in tops:
        biome.SetBiomeByVolume((x, bottom, z), (x + IrradiatedLand.CELL - 1, maxY, z + IrradiatedLand.CELL - 1), name, dimensionId)


def irradiate(controllerPos, dimensionId, size):
    centerPos = IrradiatedLand.center(controllerPos)
    radius = IrradiatedLand.radiusOf(size)
    biome = compFactory.CreateBiome(levelId)
    if biome.GetBiomeName(centerPos, dimensionId) == IrradiatedLand.BIOME_NAME:
        return
    minY, maxY = _heights(dimensionId)
    chunkSource = compFactory.CreateChunkSource(levelId)
    zones = _zones.setdefault(dimensionId, {})
    failed = 0
    for chunkPos in IrradiatedLand.chunkRange(centerPos, radius):
        if not chunkSource.CheckChunkState(dimensionId, (chunkPos[0] * IrradiatedLand.CHUNK, 0, chunkPos[1] * IrradiatedLand.CHUNK)):
            continue
        records = zones.setdefault(IrradiatedLand.chunkKey(chunkPos), {})
        cells = IrradiatedLand.cellsIn(chunkPos, centerPos, radius)
        if cells:
            _materialize(biome, chunkPos, dimensionId)
        for cell in cells:
            key = IrradiatedLand.cellKey(cell)
            if key not in records:
                records[key] = IrradiatedLand.runs(_column(biome, cell, dimensionId))
            if not biome.SetBiomeByVolume((cell[0], minY, cell[1]), (cell[0] + IrradiatedLand.CELL - 1, maxY,
                                                                    cell[1] + IrradiatedLand.CELL - 1),
                                          IrradiatedLand.BIOME, dimensionId):
                failed += 1
    if failed:
        diagnostic("irradiated land: %d columns not set around %r" % (failed, centerPos))
    _save()


def restore(dimensionId, pos):
    zones = _zones.get(dimensionId) or {}
    key = IrradiatedLand.chunkKey(IrradiatedLand.chunkOf(pos[0], pos[2]))
    records = zones.get(key)
    if records is None or not compFactory.CreateChunkSource(levelId).CheckChunkState(dimensionId, tuple(pos)):
        return False
    biome = compFactory.CreateBiome(levelId)
    minY, maxY = _heights(dimensionId)
    if records:
        _materialize(biome, IrradiatedLand.chunkOf(pos[0], pos[2]), dimensionId)
    failed = set()
    for cellText, record in records.items():
        x, z = IrradiatedLand.parseKey(cellText)
        for start, end, name in IrradiatedLand.spans(record, minY, maxY):
            name = str(IrradiatedLand.settableName(name))
            if not biome.SetBiomeByVolume((x, start, z), (x + IrradiatedLand.CELL - 1, end, z + IrradiatedLand.CELL - 1),
                                          name, dimensionId):
                failed.add(name)
    if failed:
        diagnostic("irradiated land: cannot restore biomes %s in chunk %s" % (sorted(failed), key))
    del zones[key]
    _save()
    return True


def _blockPos(entityId):
    foot = compFactory.CreatePos(entityId).GetFootPos()
    return tuple(int(math.floor(value)) for value in foot) if foot else None


def _irradiatedAt(pos, dimensionId):
    zones = _zones.get(dimensionId)
    if not zones or IrradiatedLand.chunkKey(IrradiatedLand.chunkOf(pos[0], pos[2])) not in zones:
        return False
    return compFactory.CreateBiome(levelId).GetBiomeName(pos, dimensionId) == IrradiatedLand.BIOME_NAME


def doseOf(entityId):
    pos = _blockPos(entityId)
    if pos is None:
        return 0.0
    dimensionId = compFactory.CreateDimension(entityId).GetEntityDimensionId()
    return IrradiatedLand.DOSE if _irradiatedAt(pos, dimensionId) else 0.0


def residents():
    chunkSource = compFactory.CreateChunkSource(levelId)
    found = []
    for dimensionId, zones in _zones.items():
        for key in zones:
            cx, cz = IrradiatedLand.parseKey(key)
            for entityId in chunkSource.GetChunkEntites(dimensionId, (cx * IrradiatedLand.CHUNK, 0,
                                                                      cz * IrradiatedLand.CHUNK)) or ():
                pos = _blockPos(entityId)
                if pos is not None and _irradiatedAt(pos, dimensionId):
                    found.append(entityId)
    return found
