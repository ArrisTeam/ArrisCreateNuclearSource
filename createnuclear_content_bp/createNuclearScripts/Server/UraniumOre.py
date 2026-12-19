# -*- coding: utf-8 -*-

from ..QuModLibs.Server import levelId, serverApi
from ..Shared import UraniumOre
from .Drops import normalizeAux
from .EventListen import listenServerEvent

compFactory = serverApi.GetEngineCompFactory()
_ORES = frozenset(UraniumOre.ORES)


def register(_ctx):
    listenServerEvent("StartDestroyBlockServerEvent", _onStartDestroy)
    listenServerEvent("StepOnBlockServerEvent", _onStepOn)
    listenServerEvent("ServerBlockUseEvent", _onUse)
    listenServerEvent("BlockRandomTickServerEvent", _onRandomTick)
    listenServerEvent("DestroyBlockEvent", _onDestroyBlock)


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
        _setLit((args["posX"], args["posY"], args["posZ"]), args.get("dimensionId", 0), False)


def _onDestroyBlock(args):
    if args.get("fullName") in _ORES:
        normalizeAux(args, _ORES)
