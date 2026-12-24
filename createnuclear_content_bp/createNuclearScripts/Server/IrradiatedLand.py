# -*- coding: utf-8 -*-

import math
import time
import traceback

from ..CreateSDK.ChunkTouch import touchChunk
from ..CreateSDK.Log import diagnostic
from ..QuModLibs.Server import levelId, serverApi
from ..Shared import IrradiatedLand, Radiation
from . import WorldSettings
from .EventListen import listenServerEvent
from .NuclearExplosion import HEIGHTS

compFactory = serverApi.GetEngineCompFactory()
_clock = time.clock if traceback.sys.platform == "win32" and hasattr(time, "clock") else time.time
SAVE_KEY = "createnuclear:irradiated_zones"
JOBS_KEY = "createnuclear:irradiated_jobs"
DOSE = IrradiatedLand.DOSE
BUDGET = 0.01
FIRST_BATCH = 16
RETRY_PERIOD = 100
PHASES = Radiation.CHECK_PERIOD
LOADED_PERIOD = 20
_zones = {}
_phases = {}
_jobs = []
_unsaved = set()
_loaded = {}
_repairs = {}
_tick = [0]


class _Job(object):

    def __init__(self, dimensionId, centerPos, radius, pending):
        self.dimensionId = dimensionId
        self.center = tuple(centerPos)
        self.radius = radius
        self.pending = list(pending)
        self.queue = []
        self.scanned = []
        self.ready = []
        self.batch = FIRST_BATCH
        self.nextRound = 0
        self.pausedUntil = 0
        self.failed = 0

    def record(self):
        return [self.dimensionId, list(self.center), self.radius, ";".join(IrradiatedLand.chunkKey(pos) for pos in self.pending)]


def register(_ctx):
    for container in (_zones, _phases, _unsaved, _loaded, _repairs):
        container.clear()
    del _jobs[:]
    extraData = compFactory.CreateExtraData(levelId)
    for dimension, chunks in (extraData.GetExtraData(SAVE_KEY) or {}).items():
        try:
            dimensionId = int(dimension)
            entries = [(IrradiatedLand.parseKey(key), dict(records or {})) for key, records in dict(chunks).items()]
        except (TypeError, ValueError):
            diagnostic("irradiated zones record unreadable: %r" % (dimension,))
            continue
        for chunkPos, records in entries:
            _records(dimensionId, chunkPos, records)
            if records:
                _repairs.setdefault(dimensionId, set()).add(chunkPos)
    for record in extraData.GetExtraData(JOBS_KEY) or []:
        try:
            dimensionId, centerPos, radius, pending = record
            _jobs.append(_Job(int(dimensionId), [int(value) for value in centerPos], int(radius),
                              [IrradiatedLand.parseKey(key) for key in pending.split(";") if key]))
        except (TypeError, ValueError, AttributeError):
            diagnostic("irradiated land job unreadable: %r" % (record,))
    listenServerEvent("OnSimTickServerEvent", _onTick)


def _records(dimensionId, chunkPos, records=None):
    zones = _zones.setdefault(dimensionId, {})
    key = IrradiatedLand.chunkKey(chunkPos)
    if key not in zones:
        zones[key] = {} if records is None else records
        _phases.setdefault(dimensionId, {}).setdefault(IrradiatedLand.phaseOf(chunkPos, PHASES), set()).add(chunkPos)
    return zones[key]


def _forget(dimensionId, chunkPos):
    zones = _zones[dimensionId]
    del zones[IrradiatedLand.chunkKey(chunkPos)]
    _phases[dimensionId][IrradiatedLand.phaseOf(chunkPos, PHASES)].discard(chunkPos)
    if not zones:
        del _zones[dimensionId], _phases[dimensionId]


def _saveJobs():
    WorldSettings.saveWorldData(JOBS_KEY, [job.record() for job in _jobs])


def _save():
    record = dict((str(dimension), chunks) for dimension, chunks in _zones.items() if chunks)
    written = WorldSettings.saveWorldData(SAVE_KEY, record)
    _saveJobs()
    if written:
        _unsaved.clear()
    return written


def _heights(dimensionId):
    return HEIGHTS.get(dimensionId, HEIGHTS[0])


def _isLoaded(dimensionId, chunkPos):
    return bool(compFactory.CreateChunkSource(levelId).CheckChunkState(
        dimensionId, (chunkPos[0] * IrradiatedLand.CHUNK, 0, chunkPos[1] * IrradiatedLand.CHUNK)))


def _loadedChunks(dimensionId):
    cached = _loaded.get(dimensionId)
    if cached is None or _tick[0] - cached[0] >= LOADED_PERIOD:
        chunks = compFactory.CreateChunkSource(levelId).GetLoadedChunks(dimensionId) or ()
        cached = _loaded[dimensionId] = (_tick[0], frozenset(tuple(chunkPos) for chunkPos in chunks))
    return cached[1]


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
    if compFactory.CreateBiome(levelId).GetBiomeName(centerPos, dimensionId) == IrradiatedLand.BIOME_NAME \
            or _isConverting(dimensionId, centerPos):
        return
    loaded = [chunkPos for chunkPos in IrradiatedLand.chunkRange(centerPos, radius) if _isLoaded(dimensionId, chunkPos)]
    if loaded:
        _jobs.append(_Job(dimensionId, centerPos, radius, IrradiatedLand.nearFirst(loaded, centerPos)))
        _saveJobs()


def _isPending(dimensionId, chunkPos):
    return any(job.dimensionId == dimensionId and chunkPos in job.pending for job in _jobs)


def _isConverting(dimensionId, pos):
    chunkPos = IrradiatedLand.chunkOf(pos[0], pos[2])
    return any(job.dimensionId == dimensionId and IrradiatedLand.covers(pos, job.center, job.radius) and chunkPos in job.pending
               for job in _jobs)


def _onTick(_args=None):
    _tick[0] += 1
    if not _jobs and not _repairs:
        return
    deadline = _clock() + BUDGET
    for job in list(_jobs):
        if _tick[0] < job.pausedUntil:
            continue
        if not (job.queue or job.scanned or job.ready):
            if _tick[0] < job.nextRound:
                continue
            job.nextRound = _tick[0] + RETRY_PERIOD
            job.queue = [chunkPos for chunkPos in job.pending if _isLoaded(job.dimensionId, chunkPos)]
        if not _work(job, deadline):
            return
        if not job.pending:
            _jobs.remove(job)
            _saveJobs()
            if job.failed:
                diagnostic("irradiated land: %d columns not set around %r" % (job.failed, job.center))
    if _repairs:
        _repair(deadline)


def _work(job, deadline):
    while job.queue or job.scanned or job.ready:
        if _clock() > deadline:
            return False
        if job.ready:
            _paint(job, job.ready.pop(0))
        elif job.queue and len(job.scanned) < job.batch:
            chunkPos = job.queue[0]
            if _isLoaded(job.dimensionId, chunkPos):
                if not _scan(job, chunkPos, deadline):
                    return False
                saved = (job.dimensionId, IrradiatedLand.chunkKey(chunkPos)) not in _unsaved
                (job.ready if saved else job.scanned).append(chunkPos)
            job.queue.pop(0)
        elif not _save():
            job.pausedUntil = _tick[0] + RETRY_PERIOD
            return True
        else:
            job.ready, job.scanned = job.scanned, []
            job.batch *= 2
    return True


def _scan(job, chunkPos, deadline):
    biome = compFactory.CreateBiome(levelId)
    chunkKey = IrradiatedLand.chunkKey(chunkPos)
    if chunkKey not in _zones.get(job.dimensionId, ()):
        _unsaved.add((job.dimensionId, chunkKey))
    records = _records(job.dimensionId, chunkPos)
    for cell in IrradiatedLand.cellsIn(chunkPos, job.center, job.radius):
        key = IrradiatedLand.cellKey(cell)
        if key in records:
            continue
        if _clock() > deadline:
            return False
        records[key] = IrradiatedLand.runs(_column(biome, cell, job.dimensionId))
        _unsaved.add((job.dimensionId, chunkKey))
    return True


def _paint(job, chunkPos):
    dimensionId = job.dimensionId
    if not _isLoaded(dimensionId, chunkPos):
        return
    job.failed += _paintCells(chunkPos, dimensionId, IrradiatedLand.cellsIn(chunkPos, job.center, job.radius))
    job.pending.remove(chunkPos)


def _paintCells(chunkPos, dimensionId, cells):
    if not cells:
        return 0
    minY, maxY = _heights(dimensionId)
    biome = compFactory.CreateBiome(levelId)
    _materialize(biome, chunkPos, dimensionId)
    failed = 0
    for x, z in cells:
        if not biome.SetBiomeByVolume((x, minY, z), (x + IrradiatedLand.CELL - 1, maxY, z + IrradiatedLand.CELL - 1),
                                      IrradiatedLand.BIOME, dimensionId):
            failed += 1
    touchChunk(dimensionId, chunkPos[0], chunkPos[1])
    return failed


def _repair(deadline):
    biome = compFactory.CreateBiome(levelId)
    for dimensionId, chunks in list(_repairs.items()):
        loaded = _loadedChunks(dimensionId)
        minY = _heights(dimensionId)[0]
        for chunkPos in [chunkPos for chunkPos in chunks if chunkPos in loaded]:
            if _clock() > deadline:
                return
            chunks.discard(chunkPos)
            records = (_zones.get(dimensionId) or {}).get(IrradiatedLand.chunkKey(chunkPos))
            if not records or _isPending(dimensionId, chunkPos):
                continue
            cells = sorted(IrradiatedLand.parseKey(key) for key in records)
            if biome.GetBiomeName((cells[0][0], minY, cells[0][1]), dimensionId) != IrradiatedLand.BIOME_NAME:
                failed = _paintCells(chunkPos, dimensionId, cells)
                if failed:
                    diagnostic("irradiated land: %d columns not restored to the irradiated biome in chunk %r" % (failed, chunkPos))
        if not chunks:
            del _repairs[dimensionId]


def registerTapUse(_ctx):
    from ..CreateSDK.ServerTapItemUse import register as registerTapItemUse
    from .IrradiatedLandRpc import useByTap

    registerTapItemUse(IrradiatedLand.EXTRACTOR, useByTap)


def restore(dimensionId, pos):
    chunkPos = IrradiatedLand.chunkOf(pos[0], pos[2])
    key = IrradiatedLand.chunkKey(chunkPos)
    records = (_zones.get(dimensionId) or {}).get(key)
    if records is None or _isPending(dimensionId, chunkPos) \
            or not compFactory.CreateChunkSource(levelId).CheckChunkState(dimensionId, tuple(pos)):
        return False
    biome = compFactory.CreateBiome(levelId)
    minY, maxY = _heights(dimensionId)
    if records:
        _materialize(biome, chunkPos, dimensionId)
    failed = set()
    for cellText, record in records.items():
        x, z = IrradiatedLand.parseKey(cellText)
        for start, end, name in IrradiatedLand.spans(record, minY, maxY):
            name = str(IrradiatedLand.settableName(name))
            if not biome.SetBiomeByVolume((x, start, z), (x + IrradiatedLand.CELL - 1, end, z + IrradiatedLand.CELL - 1),
                                          name, dimensionId):
                failed.add(name)
    if records:
        touchChunk(dimensionId, chunkPos[0], chunkPos[1])
    if failed:
        diagnostic("irradiated land: cannot restore biomes %s in chunk %s" % (sorted(failed), key))
    _forget(dimensionId, chunkPos)
    _save()
    return True


def _blockPos(entityId):
    foot = compFactory.CreatePos(entityId).GetFootPos()
    return tuple(int(math.floor(value)) for value in foot) if foot else None


def isIrradiated(entityId, dimensionId):
    zones = _zones.get(dimensionId)
    if not zones:
        return False
    pos = _blockPos(entityId)
    if pos is None or IrradiatedLand.chunkKey(IrradiatedLand.chunkOf(pos[0], pos[2])) not in zones:
        return False
    return compFactory.CreateBiome(levelId).GetBiomeName(pos, dimensionId) == IrradiatedLand.BIOME_NAME


def doseOf(entityId):
    if not _zones:
        return 0.0
    return DOSE if isIrradiated(entityId, compFactory.CreateDimension(entityId).GetEntityDimensionId()) else 0.0


def entitiesAt(phase):
    found = []
    for dimensionId, phases in _phases.items():
        chunks = phases.get(phase)
        if not chunks:
            continue
        loaded = _loadedChunks(dimensionId)
        chunkSource = compFactory.CreateChunkSource(levelId)
        for chunkPos in chunks:
            if chunkPos in loaded:
                pos = (chunkPos[0] * IrradiatedLand.CHUNK, 0, chunkPos[1] * IrradiatedLand.CHUNK)
                found.extend((entityId, dimensionId) for entityId in chunkSource.GetChunkEntites(dimensionId, pos) or ())
    return found
