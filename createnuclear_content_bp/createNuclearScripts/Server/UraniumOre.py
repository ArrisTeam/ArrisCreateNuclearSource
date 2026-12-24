# -*- coding: utf-8 -*-

from ..QuModLibs.Server import levelId, serverApi
from ..Shared import UraniumOre
from .EventListen import listenServerEvent

compFactory = serverApi.GetEngineCompFactory()
_SPECTATOR = serverApi.GetMinecraftEnum().GameType.Spectator
_ORES = frozenset(UraniumOre.ORES)


def register(_ctx):
    listenServerEvent("StartDestroyBlockServerEvent", _onStartDestroy)
    listenServerEvent("StepOnBlockServerEvent", _onStepOn)
    listenServerEvent("ServerBlockUseEvent", _onUse)
    listenServerEvent("BlockRandomTickServerEvent", _onRandomTick)


def _setLit(pos, dimensionId, lit):
    blockState = compFactory.CreateBlockState(levelId)
    states = blockState.GetBlockStates(pos, dimensionId)
    if not states or UraniumOre.LIT not in states or bool(states[UraniumOre.LIT]) == lit:
        return
    states[UraniumOre.LIT] = lit
    blockState.SetBlockStates(pos, states, dimensionId)


def _onStartDestroy(args):
    if args.get("blockName") in _ORES:
        pos = args["pos"]
        _setLit((int(pos[0]), int(pos[1]), int(pos[2])), args.get("dimensionId", 0), True)


def _onStepOn(args):
    if args.get("blockName") not in _ORES:
        return
    entityId = args.get("entityId")
    if entityId in (serverApi.GetPlayerList() or ()) and compFactory.CreatePlayer(entityId).isSneaking():
        return
    _setLit((args["blockX"], args["blockY"], args["blockZ"]), args.get("dimensionId", 0), True)


def _onUse(args):
    if args.get("blockName") in _ORES:
        _setLit((args["x"], args["y"], args["z"]), args.get("dimensionId", 0), True)


def _onRandomTick(args):
    if args.get("fullName") in _ORES and args.get("auxValue"):
        pos, dimensionId = (args["posX"], args["posY"], args["posZ"]), args.get("dimensionId", 0)
        if not _steppedOn(pos, dimensionId):
            _setLit(pos, dimensionId, False)


def _steppedOn(pos, dimensionId):
    low = (pos[0], pos[1] + 1, pos[2])
    high = (pos[0] + 1, pos[1] + 1 + UraniumOre.STEP_DEPTH, pos[2] + 1)
    game, players = compFactory.CreateGame(levelId), None
    for entityId in game.GetEntitiesInSquareArea(None, low, high, dimensionId) or ():
        foot = compFactory.CreatePos(entityId).GetFootPos()
        if not foot or UraniumOre.blockUnder(foot) != pos:
            continue
        players = serverApi.GetPlayerList() or () if players is None else players
        if entityId not in players:
            return True
        if not compFactory.CreatePlayer(entityId).isSneaking() and game.GetPlayerGameType(entityId) != _SPECTATOR:
            return True
    return False
