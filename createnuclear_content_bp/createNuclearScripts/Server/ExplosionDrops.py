# -*- coding: utf-8 -*-

import math
import random

from ..QuModLibs.Server import levelId, serverApi
from ..Shared import ExplosionDrops, ReactorInputs
from .Drops import dropItemStack, popResource
from .EventListen import listenServerEvent
from .ReactorInputs import takeRods

compFactory = serverApi.GetEngineCompFactory()
AIR = {"name": "minecraft:air", "aux": 0}
EMPTIED = frozenset(("minecraft:air", "minecraft:water", "minecraft:flowing_water", "minecraft:fire", "minecraft:soul_fire"))
_random = random.Random()


def register(_ctx):
    listenServerEvent("ExplosionServerEvent", _onExplosion)
    listenServerEvent("EntityDefinitionsEventServerEvent", _onEntityDefinitionEvent)


def _onEntityDefinitionEvent(args):
    entityId = args.get("entityId")
    if args.get("eventName") == ExplosionDrops.CHARGE_EVENT and entityId:
        compFactory.CreateExtraData(entityId).SetExtraData(ExplosionDrops.CHARGED_KEY, True)


def _typeOf(entityId):
    name = compFactory.CreateEngineType(entityId).GetEngineTypeStr()
    if name == "minecraft:creeper" and compFactory.CreateExtraData(entityId).GetExtraData(ExplosionDrops.CHARGED_KEY):
        return ExplosionDrops.CHARGED_CREEPER
    return name


def _nameAt(blockInfo, pos, dimensionId):
    block = blockInfo.GetBlockNew(pos, dimensionId)
    return block.get("name") if block else None


def _blastRadius(sourceId, center, dimensionId):
    hasSource = bool(sourceId) and str(sourceId) != "-1"
    if not center or (hasSource and _typeOf(sourceId) not in ExplosionDrops.POWERS):
        return None
    cell = [int(math.floor(value)) for value in center]
    low = tuple(value - ExplosionDrops.SOURCE_REACH for value in cell)
    high = tuple(value + ExplosionDrops.SOURCE_REACH + 1 for value in cell)
    found = [(_typeOf(entityId), compFactory.CreatePos(entityId).GetFootPos()) for entityId
             in compFactory.CreateGame(levelId).GetEntitiesInSquareArea(None, low, high, dimensionId) or ()]
    kind = ExplosionDrops.source(center, [entry for entry in found if entry[1]])
    if kind is None and not hasSource:
        kind = ExplosionDrops.BLOCK_BLAST
    return ExplosionDrops.POWERS.get(kind)


def _onExplosion(args):
    blocks = args.get("blocks") or []
    dimensionId = args.get("dimensionId", 0)
    blockInfo = compFactory.CreateBlockInfo(levelId)
    found, watched = [], []
    for index, entry in enumerate(blocks):
        if len(entry) > 3 and entry[3]:
            continue
        pos = (int(entry[0]), int(entry[1]), int(entry[2]))
        name = _nameAt(blockInfo, pos, dimensionId)
        if name in ExplosionDrops.HANDLED:
            found.append((index, pos, name))
        elif name and name.startswith("minecraft:") and name not in EMPTIED:
            watched.append(pos)
    radius = _blastRadius(args.get("sourceId"), args.get("explodePos"), dimensionId) if found else None
    if radius is None:
        return
    if not watched:
        watched.append(found.pop(0)[1])
    blockState = compFactory.CreateBlockState(levelId)
    taken = []
    for index, pos, name in found:
        entry = blocks[index]
        if isinstance(entry, list):
            entry[3] = True
        else:
            blocks[index] = (entry[0], entry[1], entry[2], True)
        taken.append((pos, name, blockState.GetBlockStates(pos, dimensionId) or {}))
    if taken:
        compFactory.CreateGame(levelId).AddTimer(0.0, _settle, taken, watched, radius, dimensionId)


def _settle(taken, watched, radius, dimensionId):
    blockInfo = compFactory.CreateBlockInfo(levelId)
    if not any(_nameAt(blockInfo, pos, dimensionId) in EMPTIED for pos in watched):
        return
    for pos, name, states in taken:
        if _nameAt(blockInfo, pos, dimensionId) != name:
            continue
        if name == ExplosionDrops.ROD_INPUT:
            rods = takeRods(pos, dimensionId, ReactorInputs.ROD_STACK)
            if rods:
                dropItemStack(rods, dimensionId, pos)
        blockInfo.SetBlockNew(pos, AIR, 0, dimensionId)
        for item, count in ExplosionDrops.drops(name, states, radius, _random.random, _random.randint):
            popResource({"newItemName": item, "newAuxValue": 0, "count": count}, dimensionId, pos)
