# -*- coding: utf-8 -*-

import math
import random
import time
import traceback

from ..CreateSDK.BlockRemoval import CreateBlockInitComponent, ServerWorld, onBlockRemove
from ..CreateSDK.ChunkParking import afterNativeWrite
from ..CreateSDK.Explosions import explosionCreator
from ..CreateSDK.Log import diagnostic
from ..QuModLibs.Server import Call, System as GameSystem, levelId, serverApi
from ..Shared import IrradiatedLand, NuclearExplosion, Radiation, Settings
from . import Living, NuclearExplosionRpc, WorldSettings
from .Drops import dropItemStack, gameRule
from .EventListen import listenServerEvent

compFactory = serverApi.GetEngineCompFactory()
_enum = serverApi.GetMinecraftEnum()
_blockInfo = compFactory.CreateBlockInfo(levelId)
_clock = time.clock if traceback.sys.platform == "win32" and hasattr(time, "clock") else time.time
SAVE_KEY = "createnuclear:nuclear_explosions"
BUDGET = 0.015
SAVE_PERIOD = 100
AREA_MARGIN, WIDE_MARGIN = 32, 80
WIDEN_TICKS = 100
WAIT_PERIOD = 10
SINGLE_CHEST_SLOTS = 27
PLAYER_HIT_TICKS = 10
UNBREAKABLE_RESISTANCE = 3600000.0
AIR = "minecraft:air"
AIR_BLOCK = {"name": AIR, "aux": 0}
FIRE_BLOCK = {"name": "createnuclear:enriching_fire", "aux": 0}
TNT = "minecraft:tnt"
FRAMES = frozenset(("minecraft:frame", "minecraft:glow_frame"))
SINGLE_ITEM_KEYS = ("RecordItem", "book", "Item")
TNT_FUSE_TICKS = (10, 29)
TNT_POWER = 4
CLOUD_RPC = "CreateNuclearNukeCloud"
SHAKE_INTENSITY = 0.5
HEIGHTS = {0: (-64, 319), 1: (0, 127), 2: (0, 255)}
_jobs = []
_destroyableCache = {}
_containerCache = {}
_tick = [0]
_saved = [None]


class _Job(object):

    def __init__(self, dimensionId, originPos, size, griefing, resume=0, age=0, waiting=()):
        self.dimensionId = dimensionId
        self.origin = tuple(originPos)
        self.size = float(size)
        self.griefing = bool(griefing)
        self.center = NuclearExplosion.blockOf(self.origin)
        self.radius = NuclearExplosion.radiusOf(self.size)
        self.ticks = NuclearExplosion.activeTicks(self.size, self.griefing)
        self.age = age
        self.next = resume
        self.waiting = dict((chunk, []) for chunk in waiting)
        self.ready = []
        self.waited = 0
        self.crater = None
        self.areaKey = None
        self.hits = {}

    def carved(self):
        if not self.griefing:
            return True
        return self.crater is not None and self.next >= len(self.crater.columns) and not self.waiting and not self.ready

    def record(self):
        left = sorted(set(self.waiting) | set(chunk for chunk, _indices in self.ready))
        return [self.dimensionId, list(self.origin), self.size, self.griefing, self.next, min(self.age, self.ticks),
                ";".join(IrradiatedLand.chunkKey(chunk) for chunk in left)]


def register(_ctx):
    listenServerEvent("OnSimTickServerEvent", _onTick)
    listenServerEvent("DelServerPlayerEvent", _onPlayerLeft)
    listenServerEvent("DimensionChangeServerEvent", _onPlayerChangedDimension)
    _load()


def _onPlayerLeft(args):
    NuclearExplosionRpc.forget((args or {}).get("id"))


def _onPlayerChangedDimension(args):
    NuclearExplosionRpc.stopShake((args or {}).get("playerId"))


def detonate(controllerPos, dimensionId, size):
    detonateAt(NuclearExplosion.origin(controllerPos), dimensionId, size)


def detonateAt(origin, dimensionId, size):
    """A moving controller has already projected the complete local offset."""
    griefing = gameRule("cheat_info", "mob_griefing") and WorldSettings.enabled(Settings.NUKE_BREAKS_BLOCKS)
    job = _Job(dimensionId, origin, size, griefing)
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
    shakeSeconds = NuclearExplosion.shakeTicks(NuclearExplosion.cloudLifetime(job.size)) / 20.0
    command = compFactory.CreateCommand(levelId)
    for playerId in serverApi.GetPlayerList() or ():
        if compFactory.CreateDimension(playerId).GetEntityDimensionId() == job.dimensionId:
            flashed = NuclearExplosionRpc.wantsFlash(playerId) and bool(command.SetCommand(flash, playerId))
            Call(playerId, CLOUD_RPC, x, float(cloudY), z, job.size, flashed)
            NuclearExplosionRpc.startShake(playerId, SHAKE_INTENSITY, shakeSeconds)


def _load():
    for record in compFactory.CreateExtraData(levelId).GetExtraData(SAVE_KEY) or []:
        try:
            dimensionId, originPos, size, griefing, resume, age = record[:6]
            waiting = [IrradiatedLand.parseKey(key) for key in (record[6] if len(record) > 6 else "").split(";") if key]
            _jobs.append(_Job(int(dimensionId), [float(value) for value in originPos], float(size), bool(griefing),
                              int(resume), int(age), waiting))
        except (TypeError, ValueError, AttributeError):
            diagnostic("nuclear explosion record unreadable: %r" % (record,))


def _save():
    records = [job.record() for job in _jobs]
    if records != _saved[0] and WorldSettings.saveWorldData(SAVE_KEY, records):
        _saved[0] = records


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
        if not Living.isLiving(entityId):
            continue
        name = compFactory.CreateEngineType(entityId).GetEngineTypeStr()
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
            if name == Living.PACKAGE:
                continue
        motionComp = compFactory.CreateActorMotion(entityId)
        if not isPlayer:
            motionComp.SetMotion(motion)
        elif damage > 0 and game.GetPlayerGameType(entityId) != _enum.GameType.Creative \
                and job.age - job.hits.get(entityId, -PLAYER_HIT_TICKS) >= PLAYER_HIT_TICKS:
            job.hits[entityId] = job.age
            motionComp.SetPlayerMotion(NuclearExplosion.syncedMotion(motion))


def _prepare(job):
    minY, maxY = HEIGHTS.get(job.dimensionId, HEIGHTS[0])
    job.crater = NuclearExplosion.Crater(job.center, job.size, minY, maxY)
    _loadArea(job, "createnuclear_nuke_%d_%d_%d_%d" % ((job.dimensionId,) + job.center), AREA_MARGIN)
    if job.waiting:
        for index in range(min(job.next, len(job.crater.columns)) - 1, -1, -1):
            x, z, _d2 = job.crater.columns[index]
            if (x >> 4, z >> 4) in job.waiting:
                job.waiting[(x >> 4, z >> 4)].append(index)
        job.waiting = dict((chunk, indices) for chunk, indices in job.waiting.items() if indices)


def _loadArea(job, key, margin):
    minY, maxY = HEIGHTS.get(job.dimensionId, HEIGHTS[0])
    cx, _cy, cz = job.center
    reach = job.radius + margin
    chunkSource = compFactory.CreateChunkSource(levelId)
    chunkSource.DeleteArea(key)
    chunkSource.SetAddArea(key, job.dimensionId, (cx - reach, minY, cz - reach), (cx + reach, maxY, cz + reach))
    if job.areaKey:
        chunkSource.DeleteArea(job.areaKey)
    job.areaKey = key


def _carve(job, deadline):
    if job.crater is None:
        _prepare(job)
    if job.waiting:
        _awaitChunks(job)
    loaded = {}
    while job.ready:
        chunk, indices = job.ready[-1]
        if not _chunkReady(job.dimensionId, chunk, loaded):
            job.waiting[chunk] = indices
            job.ready.pop()
            continue
        while indices:
            if _clock() > deadline:
                return
            _carveColumn(job, *job.crater.columns[indices[-1]])
            indices.pop()
        job.ready.pop()
    columns = job.crater.columns
    while job.next < len(columns):
        if _clock() > deadline:
            return
        x, z, d2 = columns[job.next]
        chunk = (x >> 4, z >> 4)
        if _chunkReady(job.dimensionId, chunk, loaded):
            _carveColumn(job, x, z, d2)
        else:
            job.waiting.setdefault(chunk, []).insert(0, job.next)
        job.next += 1


def _awaitChunks(job):
    job.waited += 1
    if job.waited % WAIT_PERIOD == 0:
        for _nearest, chunk in sorted(((indices[-1], chunk) for chunk, indices in job.waiting.items()), reverse=True):
            if _chunkReady(job.dimensionId, chunk, {}):
                job.ready.append((chunk, job.waiting.pop(chunk)))
    if job.waited == WIDEN_TICKS and job.waiting:
        _loadArea(job, job.areaKey + "_wide", WIDE_MARGIN)


def _chunkReady(dimensionId, chunk, loaded):
    ready = loaded.get(chunk)
    if ready is None:
        ready = loaded[chunk] = bool(compFactory.CreateChunkSource(levelId).CheckChunkState(
            dimensionId, (chunk[0] << 4, 0, chunk[1] << 4)))
    return ready


def _nameAt(pos, dimensionId):
    block = _blockInfo.GetBlockNew(pos, dimensionId)
    return block.get("name") if block else None


def _nbtValue(entry, key, default=None):
    value = entry.get(key)
    return value.get("__value__", default) if isinstance(value, dict) else default


def _nbtItems(data):
    items = []
    for entry in list(data.get("Items") or ()) + [data[key] for key in SINGLE_ITEM_KEYS if data.get(key)]:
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
        return [], None
    if kind in (None, "slots"):
        itemComp = compFactory.CreateItem(levelId)
        size = itemComp.GetContainerSize(pos, dimensionId)
        if size > 0:
            _containerCache[name] = "slots"
            stacks = [(slot, itemComp.GetContainerItem(pos, slot, dimensionId, True)) for slot in range(size)]
            halves = _splitChest(pos, dimensionId, stacks)
            if halves:
                return halves
            for slot, item in stacks:
                if item:
                    itemComp.SpawnItemToContainer({}, slot, pos, dimensionId)
            return [item for _slot, item in stacks if item], None
    data = _blockInfo.GetBlockEntityData(dimensionId, pos) or {}
    if kind is None:
        _containerCache[name] = "nbt" if data else False
    return _nbtItems(data), None


def _splitChest(pos, dimensionId, stacks):
    data = _blockInfo.GetBlockEntityData(dimensionId, pos) or {}
    if "pairx" not in data or len(stacks) <= int(_nbtValue(data, "CustomSize") or SINGLE_CHEST_SLOTS):
        return None
    half = len(stacks) // 2
    first, second = stacks[:half], stacks[half:]
    mine, rest = (first, second) if _nbtValue(data, "pairlead") else (second, first)
    other = (_nbtValue(data, "pairx"), pos[1], _nbtValue(data, "pairz"))
    return [item for _slot, item in mine if item], (other, [(slot % half, item) for slot, item in rest if item])


def _setAir(pos, dimensionId, name):
    _blockInfo.SetBlockNew(pos, AIR_BLOCK, 0, dimensionId, False, True)
    if _nameAt(pos, dimensionId) not in (None, AIR, name):
        _blockInfo.SetBlockNew(pos, AIR_BLOCK, 0, dimensionId, False, True)


def _removeBlock(pos, dimensionId, block):
    name = block["name"]
    if name in CreateBlockInitComponent:
        _setAir(pos, dimensionId, name)
        if ServerWorld().getEntityByPos(pos, dimensionId) is not None and _nameAt(pos, dimensionId) != name:
            onBlockRemove({"x": pos[0], "y": pos[1], "z": pos[2], "dimension": dimensionId, "dimensionId": dimensionId,
                           "fullName": name, "auxValue": block.get("aux", 0)})
        return
    items, otherHalf = ([], None) if name.endswith("shulker_box") or name == TNT else _containerItems(pos, dimensionId, name)
    _setAir(pos, dimensionId, name)
    if otherHalf:
        _refillChest(dimensionId, *otherHalf)
    if name == TNT:
        _primeTnt(pos, dimensionId)
    if name in FRAMES:
        items = [{"newItemName": name, "newAuxValue": 0, "count": 1}] + items if gameRule("cheat_info", "entities_drop_loot") else []
    for item in items:
        dropItemStack(item, dimensionId, pos)


def _refillChest(dimensionId, pos, stacks):
    itemComp = compFactory.CreateItem(levelId)
    for slot, item in stacks:
        itemComp.SpawnItemToContainer(item, slot, pos, dimensionId)
    if stacks:
        afterNativeWrite(pos, dimensionId)


def _primeTnt(pos, dimensionId):
    entityId = GameSystem.CreateEngineEntityByTypeStr(TNT, (pos[0] + 0.5, pos[1], pos[2] + 0.5), (0, 0), dimensionId)
    if entityId:
        compFactory.CreateGame(levelId).AddTimer(random.randint(*TNT_FUSE_TICKS) / 20.0, _detonateTnt, entityId, dimensionId)


def _detonateTnt(entityId, dimensionId):
    pos = compFactory.CreatePos(entityId).GetFootPos()
    creator = explosionCreator(dimensionId, pos) if pos else None
    if creator and compFactory.CreateExplosion(levelId).CreateExplosion((pos[0], pos[1] + 0.0625, pos[2]), TNT_POWER, False, True,
                                                                        entityId, creator):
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
        if name and name != AIR and not _isLiquid((x, below, z), dimensionId, name):
            _blockInfo.SetBlockNew((x, y, z), FIRE_BLOCK, 0, dimensionId, False, True)


def _isLiquid(pos, dimensionId, name):
    liquid = _blockInfo.GetLiquidBlock(pos, dimensionId)
    return bool(liquid) and liquid.get("name") == name


def _destroyable(name):
    known = _destroyableCache.get(name)
    if known is None:
        info = _blockInfo.GetBlockBasicInfo(name) or {}
        known = _destroyableCache[name] = float(info.get("explosionResistance") or 0.0) < UNBREAKABLE_RESISTANCE
    return known
