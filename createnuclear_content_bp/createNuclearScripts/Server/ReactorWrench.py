# -*- coding: utf-8 -*-

from ..CreateSDK.Wrench import isShifting, mayBuild, removeWithWrench
from ..QuModLibs.Server import levelId, serverApi
from ..Shared import Reactor, ReactorInputs
from ..Shared.ReactorInputs import OPPOSITE6
from .Drops import dropItemStack
from .EventListen import listenServerEvent
from .ReactorInputs import takeRods
from .UseCooldown import cooledDown

WRENCH = "create:wrench"
HOPPER = "minecraft:hopper"
CASTABLE = (Reactor.CASING, Reactor.CORE)
FACES = ("down", "up", "north", "south", "west", "east")
CAST_MESSAGE = "reactor.update.casing.input"
compFactory = serverApi.GetEngineCompFactory()


def register(_ctx):
    listenServerEvent("ServerItemUseOnEvent", _onWrenchUse)


def _onWrenchUse(args):
    blockName = args.get("blockName")
    if (args.get("itemDict") or {}).get("newItemName") != WRENCH:
        return
    if blockName == Reactor.ROD_INPUT:
        _onRodInputWrenched(args)
    elif blockName in CASTABLE:
        _onCasingWrenched(args)


def _onRodInputWrenched(args):
    playerId = args["entityId"]
    if not isShifting(playerId) or not mayBuild(serverApi, playerId):
        return
    args["ret"] = True
    if cooledDown(playerId):
        _dismantleRodInput(playerId, (args["x"], args["y"], args["z"]), args.get("dimensionId", 0),
                           args.get("blockAuxValue", 0))


def _onCasingWrenched(args):
    playerId = args["entityId"]
    face = args.get("face")
    if isShifting(playerId) or not mayBuild(serverApi, playerId) or face not in range(len(FACES)):
        return
    offhand = compFactory.CreateItem(playerId).GetPlayerItem(serverApi.GetMinecraftEnum().ItemPosType.OFFHAND, 0) or {}
    if offhand.get("newItemName") != HOPPER:
        return
    args["ret"] = True
    if cooledDown(playerId):
        castRodInput(playerId, (args["x"], args["y"], args["z"]), args.get("dimensionId", 0), FACES[face])


def castRodInput(playerId, pos, dimensionId, facing):
    blockInfo = compFactory.CreateBlockInfo(levelId)
    if (blockInfo.GetBlockNew(pos, dimensionId) or {}).get("name") not in CASTABLE:
        return False
    if not blockInfo.SetBlockNew(pos, {"name": Reactor.ROD_INPUT, "aux": 0}, 0, dimensionId):
        return False
    states = compFactory.CreateBlockState(levelId).GetBlockStates(pos, dimensionId) or {}
    states["minecraft:facing_direction"] = OPPOSITE6[facing]
    compFactory.CreateBlockState(levelId).SetBlockStates(pos, states, dimensionId)
    compFactory.CreateCommand(levelId).SetCommand(
        '/tellraw @s {"rawtext":[{"translate":"%s"}]}' % CAST_MESSAGE, playerId)
    from .Reactor import findControllers

    compFactory.CreateGame(levelId).AddTimer(0.05, findControllers, pos, dimensionId, True)
    return True


def _dismantleRodInput(playerId, pos, dimensionId, auxValue):
    rods = takeRods(pos, dimensionId, ReactorInputs.ROD_STACK)
    if rods:
        dropItemStack(rods, dimensionId, pos)
    removeWithWrench(playerId, pos, dimensionId, Reactor.ROD_INPUT, auxValue, (Reactor.ROD_INPUT,))
