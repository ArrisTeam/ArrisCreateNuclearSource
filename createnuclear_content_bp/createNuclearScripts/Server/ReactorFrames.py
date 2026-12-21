# -*- coding: utf-8 -*-

from ..QuModLibs.Server import levelId, serverApi
from ..Shared import Reactor

compFactory = serverApi.GetEngineCompFactory()
_cleared = {}


def update(comp, controllerPos, dimensionId, tanks):
    fluid = next((tank.fluid for tank in tanks if tank.fluid and int(tank.amount) > 0), None)
    fill = Reactor.frameFill(sum(int(tank.amount) for tank in tanks), sum(int(tank.capacity) for tank in tanks)) if fluid else 0
    fluid = fluid if fill > 0 else ""
    if comp.frameFluid != fluid:
        comp.frameFluid = fluid
    if comp.frameFill != fill:
        comp.frameFill = fill
    _clearBaked(comp, controllerPos, dimensionId)


def _clearBaked(comp, controllerPos, dimensionId):
    key = (dimensionId, tuple(controllerPos))
    signature = (int(comp.size or 0), comp.facing)
    if not (signature[0] and signature[1]) or _cleared.get(key) == signature:
        return
    _cleared[key] = signature
    for pos in Reactor.framePositions(key[1], signature[0], signature[1]):
        _setFrame(pos, dimensionId, Reactor.FRAME_NO_FLUID, 0)


def clear(controllerPos, dimensionId):
    _cleared.pop((dimensionId, tuple(controllerPos)), None)


def _setFrame(pos, dimensionId, fluidState, level):
    if (compFactory.CreateBlockInfo(levelId).GetBlockNew(pos, dimensionId) or {}).get("name") != Reactor.FRAME:
        return
    blockState = compFactory.CreateBlockState(levelId)
    states = blockState.GetBlockStates(pos, dimensionId) or {}
    if states.get(Reactor.FRAME_FLUID) == fluidState and states.get(Reactor.FRAME_LEVEL) == level:
        return
    states[Reactor.FRAME_FLUID] = fluidState
    states[Reactor.FRAME_LEVEL] = level
    blockState.SetBlockStates(pos, states, dimensionId)
