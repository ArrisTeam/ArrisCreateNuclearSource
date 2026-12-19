# -*- coding: utf-8 -*-

import random

from ..QuModLibs.Server import levelId, serverApi
from ..Shared import ExplosionDrops, ReactorInputs
from .Drops import dropItemStack, popResource
from .EventListen import listenServerEvent
from .ReactorInputs import takeRods

compFactory = serverApi.GetEngineCompFactory()
AIR = {"name": "minecraft:air", "aux": 0}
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


def _sourceType(sourceId, center, dimensionId):
    if sourceId and sourceId != "-1":
        name = _typeOf(sourceId)
        if name in ExplosionDrops.POWERS:
            return name
    reach = ExplosionDrops.SOURCE_REACH
    low = (center[0] - reach, center[1] - reach, center[2] - reach)
    high = (center[0] + reach, center[1] + reach, center[2] + reach)
    for entityId in compFactory.CreateGame(levelId).GetEntitiesInSquareArea(None, low, high, dimensionId) or ():
        name = _typeOf(entityId)
        if name in ExplosionDrops.POWERS:
            return name
    return None


def _onExplosion(args):
    blocks = args.get("blocks") or []
    dimensionId = args.get("dimensionId", 0)
    blockInfo = compFactory.CreateBlockInfo(levelId)
    found = []
    for index, entry in enumerate(blocks):
        pos = (int(entry[0]), int(entry[1]), int(entry[2]))
        block = blockInfo.GetBlockNew(pos, dimensionId)
        name = block.get("name") if block else None
        if name in ExplosionDrops.HANDLED and not (len(entry) > 3 and entry[3]):
            found.append((index, pos, name))
    if not found:
        return
    center = tuple(float(value) for value in (args.get("explodePos") or (0.0, 0.0, 0.0)))
    sourceType = _sourceType(args.get("sourceId"), center, dimensionId)
    if sourceType in ExplosionDrops.NO_DECAY:
        return
    blockState = compFactory.CreateBlockState(levelId)
    taken = []
    for index, pos, name in found:
        entry = blocks[index]
        if isinstance(entry, list):
            entry[3] = True
        else:
            blocks[index] = (entry[0], entry[1], entry[2], True)
        taken.append((pos, name, blockState.GetBlockStates(pos, dimensionId) or {}))
    radius = ExplosionDrops.radius(sourceType, center, [entry[:3] for entry in blocks])
    compFactory.CreateGame(levelId).AddTimer(0.0, _settle, taken, radius, dimensionId)


def _settle(taken, radius, dimensionId):
    blockInfo = compFactory.CreateBlockInfo(levelId)
    for pos, name, states in taken:
        block = blockInfo.GetBlockNew(pos, dimensionId)
        if not block or block.get("name") != name:
            continue
        if name == ExplosionDrops.ROD_INPUT:
            rods = takeRods(pos, dimensionId, ReactorInputs.ROD_STACK)
            if rods:
                dropItemStack(rods, dimensionId, pos)
        blockInfo.SetBlockNew(pos, AIR, 0, dimensionId)
        for item, count in ExplosionDrops.drops(name, states, radius, _random.random, _random.randint):
            popResource({"newItemName": item, "newAuxValue": 0, "count": count}, dimensionId, pos)
