# -*- coding: utf-8 -*-

import math
import random
import time

from ..CreateSDK.BlockRemoval import CreateBlockInitComponent, ServerWorld, onBlockRemove
from ..CreateSDK.Log import diagnostic
from ..QuModLibs.Server import Call, System as GameSystem, levelId, serverApi
from ..Shared import NuclearExplosion, Radiation, Settings
from . import NuclearExplosionRpc, WorldSettings
from .EventListen import listenServerEvent

compFactory = serverApi.GetEngineCompFactory()
_enum = serverApi.GetMinecraftEnum()
_blockInfo = compFactory.CreateBlockInfo(levelId)
_clock = getattr(time, "clock", None) or time.time
SAVE_KEY = "createnuclear:nuclear_explosions"
BUDGET = 0.015
SAVE_PERIOD = 100
AREA_MARGIN = 32
GIVE_UP_TICKS = 600
PLAYER_HIT_TICKS = 10
UNBREAKABLE_RESISTANCE = 3600000.0
AIR = "minecraft:air"
AIR_BLOCK = {"name": AIR, "aux": 0}
FIRE_BLOCK = {"name": "createnuclear:enriching_fire", "aux": 0}
TNT = "minecraft:tnt"
TNT_FUSE_TICKS = (10, 29)
TNT_POWER = 4
CLOUD_RPC = "CreateNuclearNukeCloud"
SHAKE_INTENSITY = 0.5
HEIGHTS = {0: (-64, 319), 1: (0, 127), 2: (0, 255)}
_jobs = []
_destroyableCache = {}
_containerCache = {}
_tick = [0]


class _Job(object):
    def __init__(self, dimensionId, originPos, size, griefing, resume=0, age=0):
        self.dimensionId = dimensionId
        self.origin = tuple(originPos)
        self.size = float(size)
        self.griefing = bool(griefing)
        self.center = NuclearExplosion.blockOf(self.origin)
        self.radius = NuclearExplosion.radiusOf(self.size)
        self.ticks = NuclearExplosion.activeTicks(self.size, self.griefing)
        self.age = age
        self.next = resume
        self.deferred = []
        self.crater = None
        self.areaKey = None
        self.stalled = 0
        self.hits = {}

    def carved(self):
        if not self.griefing:
            return True
        return self.crater is not None and self.next >= len(self.crater.columns) and not self.deferred

    def record(self):
        return [self.dimensionId, list(self.origin), self.size, self.griefing, min([self.next] + self.deferred), self.age]


def register(_ctx):
    listenServerEvent("OnSimTickServerEvent", _onTick)
    listenServerEvent("DelServerPlayerEvent", _onPlayerLeft)
    _load()


def _onPlayerLeft(args):
    NuclearExplosionRpc.forget((args or {}).get("id"))


def detonate(controllerPos, dimensionId, size):
    griefing = _mobGriefing() and WorldSettings.enabled(Settings.NUKE_BREAKS_BLOCKS)
    job = _Job(dimensionId, NuclearExplosion.origin(controllerPos), size, griefing)
    _jobs.append(job)
    _save()
    _announceCloud(job)


def active():
    return list(_jobs)


def _announceCloud(job):
    x, y, z = job.origin
    column = int(math.floor(x)), int(math.floor(z))
    minY = HEIGHTS.get(job.dimensionId, HEIGHTS[0])[0]
    cloudY = NuclearExplosion.cloudHeight(
        y, job.radius, minY, lambda level: _destroyable(_nameAt((column[0], level, column[1]), job.dimensionId) or AIR))
    flash = "/camera @s fade time %.2f %.2f %.2f color 255 255 255" % NuclearExplosion.FLASH_SECONDS
    shake = "/camerashake add @s %.2f %.2f positional" % (
        SHAKE_INTENSITY, NuclearExplosion.shakeTicks(NuclearExplosion.cloudLifetime(job.size)) / 20.0)
    command = compFactory.CreateCommand(levelId)
    for playerId in serverApi.GetPlayerList() or ():
        if compFactory.CreateDimension(playerId).GetEntityDimensionId() == job.dimensionId:
            Call(playerId, CLOUD_RPC, x, float(cloudY), z, job.size)
            if NuclearExplosionRpc.wantsFlash(playerId):
                command.SetCommand(flash, playerId)
            if NuclearExplosionRpc.wantsShake(playerId):
                command.SetCommand(shake, playerId)


def _mobGriefing():
    rules = compFactory.CreateGame(levelId).GetGameRulesInfoServer() or {}
    return bool((rules.get("cheat_info") or {}).get("mob_griefing", True))


def _load():
    for record in compFactory.CreateExtraData(levelId).GetExtraData(SAVE_KEY) or []:
        try:
            dimensionId, originPos, size, griefing, resume, age = record
            _jobs.append(_Job(int(dimensionId), [float(value) for value in originPos], float(size), bool(griefing),
                              int(resume), int(age)))
        except (TypeError, ValueError):
            diagnostic("nuclear explosion record unreadable: %r" % (record,))


def _save():
    compFactory.CreateExtraData(levelId).SetExtraData(SAVE_KEY, [job.record() for job in _jobs])


def _onTick(_args=None):
    if not _jobs:
        return
    _tick[0] += 1
    deadline = _clock() + BUDGET
    for job in list(_jobs):
        job.age += 1
        if job.age <= job.ticks:
            _blast(job)
        if not job.carved():
            _carve(job, deadline)
        if job.age >= job.ticks and job.carved():
            _finish(job)
    if _jobs and _tick[0] % SAVE_PERIOD == 0:
        _save()


def _finish(job):
    _jobs.remove(job)
    if job.areaKey:
        compFactory.CreateChunkSource(levelId).DeleteArea(job.areaKey)
    _save()


def _blast(job):
    low, high = NuclearExplosion.killBox(job.origin, job.radius)
    low = tuple(int(math.floor(value)) for value in low)
    high = tuple(int(math.ceil(value)) for value in high)
    game = compFactory.CreateGame(levelId)
    for entityId in game.GetEntitiesInSquareArea(None, low, high, job.dimensionId) or ():
        engineType = compFactory.CreateEngineType(entityId)
        if not (engineType.GetEngineType() or 0) & _enum.EntityType.Mob:
            continue
        name = engineType.GetEngineTypeStr()
        isPlayer = name == "minecraft:player"
        if isPlayer and game.GetPlayerGameType(entityId) == _enum.GameType.Spectator:
            continue
        pos = compFactory.CreatePos(entityId).GetFootPos()
        if not pos:
            continue
        damage, motion = NuclearExplosion.blast(job.origin, pos, job.size, job.radius, isPlayer,
                                                name in Radiation.IMMUNE_ENTITIES)
        if damage > 0:
            compFactory.CreateHurt(entityId).Hurt(damage, _enum.ActorDamageCause.Custom, None, None, False,
                                                  Radiation.DAMAGE_TAG)
        motionComp = compFactory.CreateActorMotion(entityId)
        if not isPlayer:
            motionComp.SetMotion(motion)
        elif damage > 0 and game.GetPlayerGameType(entityId) != _enum.GameType.Creative \
                and job.age - job.hits.get(entityId, -PLAYER_HIT_TICKS) >= PLAYER_HIT_TICKS:
            job.hits[entityId] = job.age
            motionComp.SetPlayerMotion(motion)


def _prepare(job):
    minY, maxY = HEIGHTS.get(job.dimensionId, HEIGHTS[0])
    job.crater = NuclearExplosion.Crater(job.center, job.size, minY, maxY)
    cx, cy, cz = job.center
    reach = job.radius + AREA_MARGIN
    job.areaKey = "createnuclear_nuke_%d_%d_%d_%d" % (job.dimensionId, cx, cy, cz)
    chunkSource = compFactory.CreateChunkSource(levelId)
    chunkSource.DeleteArea(job.areaKey)
    chunkSource.SetAddArea(job.areaKey, job.dimensionId, (cx - reach, minY, cz - reach), (cx + reach, maxY, cz + reach))


def _carve(job, deadline):
    if job.crater is None:
        _prepare(job)
    columns = job.crater.columns
    ready = {}
    while job.next < len(columns):
        if _clock() > deadline:
            return
        x, z, d2 = columns[job.next]
        if _chunkReady(job.dimensionId, x, z, ready):
            _carveColumn(job, x, z, d2)
        else:
            job.deferred.append(job.next)
        job.next += 1
    if job.deferred:
        _retryDeferred(job, deadline, ready)


def _retryDeferred(job, deadline, ready):
    columns = job.crater.columns
    waiting, outOfTime = [], False
    for index in job.deferred:
        x, z, d2 = columns[index]
        outOfTime = outOfTime or _clock() > deadline
        if outOfTime or not _chunkReady(job.dimensionId, x, z, ready):
            waiting.append(index)
        else:
            _carveColumn(job, x, z, d2)
    progressed = len(waiting) < len(job.deferred)
    job.deferred = waiting
    job.stalled = 0 if progressed or outOfTime else job.stalled + 1
    if waiting and job.stalled > GIVE_UP_TICKS:
        diagnostic("nuclear explosion at %r: %d columns never loaded, skipped" % (job.center, len(waiting)))
        job.deferred = []


def _chunkReady(dimensionId, x, z, ready):
    key = (x >> 4, z >> 4)
    loaded = ready.get(key)
    if loaded is None:
        loaded = ready[key] = bool(compFactory.CreateChunkSource(levelId).CheckChunkState(dimensionId, (x, 0, z)))
    return loaded


def _nameAt(pos, dimensionId):
    block = _blockInfo.GetBlockNew(pos, dimensionId)
    return block.get("name") if block else None


def _nbtValue(entry, key, default=None):
    value = entry.get(key)
    return value.get("__value__", default) if isinstance(value, dict) else default


def _nbtItems(data):
    items = []
    for entry in data.get("Items") or ():
        name, count = _nbtValue(entry, "Name"), int(_nbtValue(entry, "Count", 0) or 0)
        if not name or count <= 0:
            continue
        item = {"newItemName": name, "newAuxValue": int(_nbtValue(entry, "Damage", 0) or 0), "count": count}
        if isinstance(entry.get("tag"), dict):
            item["userData"] = entry["tag"]
        items.append(item)
    return items


def _containerItems(pos, dimensionId, name):
    kind = _containerCache.get(name)
    if kind is False:
        return []
    if kind in (None, "slots"):
        itemComp = compFactory.CreateItem(levelId)
        size = itemComp.GetContainerSize(pos, dimensionId)
        if size > 0:
            _containerCache[name] = "slots"
            items = []
            for slot in range(size):
                item = itemComp.GetContainerItem(pos, slot, dimensionId, True)
                if item:
                    items.append(item)
                    itemComp.SpawnItemToContainer({}, slot, pos, dimensionId)
            return items
    data = _blockInfo.GetBlockEntityData(dimensionId, pos) or {}
    if kind is None:
        _containerCache[name] = "nbt" if data else False
    return _nbtItems(data)


def _removeBlock(pos, dimensionId, block):
    name = block["name"]
    if name in CreateBlockInitComponent:
        _blockInfo.SetBlockNew(pos, AIR_BLOCK, 0, dimensionId, False, True)
        if ServerWorld().getEntityByPos(pos, dimensionId) is not None and _nameAt(pos, dimensionId) != name:
            onBlockRemove({"x": pos[0], "y": pos[1], "z": pos[2], "dimension": dimensionId, "dimensionId": dimensionId,
                           "fullName": name, "auxValue": block.get("aux", 0)})
        return
    items = [] if name.endswith("shulker_box") or name == TNT else _containerItems(pos, dimensionId, name)
    _blockInfo.SetBlockNew(pos, AIR_BLOCK, 0, dimensionId, False, True)
    if name == TNT:
        _primeTnt(pos, dimensionId)
    from .Drops import dropItemStack

    for item in items:
        dropItemStack(item, dimensionId, pos)


def _primeTnt(pos, dimensionId):
    entityId = GameSystem.CreateEngineEntityByTypeStr(TNT, (pos[0] + 0.5, pos[1], pos[2] + 0.5), (0, 0), dimensionId)
    if entityId:
        compFactory.CreateGame(levelId).AddTimer(random.randint(*TNT_FUSE_TICKS) / 20.0, _detonateTnt, entityId)


def _detonateTnt(entityId):
    if not compFactory.CreateGame(levelId).IsEntityAlive(entityId):
        return
    pos = compFactory.CreatePos(entityId).GetFootPos()
    if pos:
        compFactory.CreateExplosion(levelId).CreateExplosion((pos[0], pos[1] + 0.0625, pos[2]), TNT_POWER, False, True,
                                                             entityId, entityId)
    GameSystem.DestroyEntity(entityId)


def _carveColumn(job, x, z, d2):
    cells = job.crater.cells(x, z, d2)
    if not cells:
        return
    dimensionId = job.dimensionId
    names, carved, fires = {}, set(), []
    for y in cells:
        block = _blockInfo.GetBlockNew((x, y, z), dimensionId) or {}
        name = names[y] = block.get("name")
        if not name or name == AIR or not _destroyable(name):
            continue
        _removeBlock((x, y, z), dimensionId, block)
        carved.add(y)
        if random.random() < NuclearExplosion.FIRE_CHANCE:
            fires.append(y)
    for y in fires:
        below = y - 1
        if below in carved:
            continue
        name = names[below] if below in names else _nameAt((x, below, z), dimensionId)
        if name and name != AIR:
            _blockInfo.SetBlockNew((x, y, z), FIRE_BLOCK, 0, dimensionId, False, True)


def _destroyable(name):
    known = _destroyableCache.get(name)
    if known is None:
        info = _blockInfo.GetBlockBasicInfo(name) or {}
        known = _destroyableCache[name] = float(info.get("explosionResistance") or 0.0) < UNBREAKABLE_RESISTANCE
    return known
