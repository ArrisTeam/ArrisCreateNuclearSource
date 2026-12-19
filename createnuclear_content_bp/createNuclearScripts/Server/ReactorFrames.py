# -*- coding: utf-8 -*-

from ..QuModLibs.Server import levelId, serverApi
from ..Shared import Reactor

compFactory = serverApi.GetEngineCompFactory()
_shown = {}


def update(comp, controllerPos, dimensionId, tanks):
    key = (dimensionId, tuple(controllerPos))
    signature = (int(comp.size or 0), comp.facing)
    previous = _shown.get(key)
    if previous is not None and previous[0] == signature:
        positions = previous[1]
    else:
        positions = Reactor.framePositions(key[1], signature[0], signature[1]) if signature[0] and signature[1] else []
        previous = None
    fluid = next((tank.fluid for tank in tanks if tank.fluid and int(tank.amount) > 0), None)
    fluidState = Reactor.FRAME_FLUIDS.get(fluid, Reactor.FRAME_NO_FLUID)
    if fluidState == Reactor.FRAME_NO_FLUID:
        levels = [0] * len(positions)
    else:
        capacity = sum(int(tank.capacity) for tank in tanks)
        amount = sum(int(tank.amount) for tank in tanks)
        levels = Reactor.frameLevels(positions, float(amount) / capacity if capacity > 0 else 0.0)
    wanted = [(fluidState if level else Reactor.FRAME_NO_FLUID, Reactor.frameLevelState(level)) for level in levels]
    _shown[key] = (signature, positions, wanted)
    for index, pos in enumerate(positions):
        if previous is None or previous[2][index] != wanted[index]:
            _setFrame(pos, dimensionId, wanted[index][0], wanted[index][1])


def forgetFrame(pos, dimensionId):
    pos = tuple(pos)
    for key, shown in list(_shown.items()):
        if key[0] == dimensionId and pos in shown[1]:
            del _shown[key]


def clear(controllerPos, dimensionId):
    shown = _shown.pop((dimensionId, tuple(controllerPos)), None)
    for pos in shown[1] if shown else ():
        _setFrame(pos, dimensionId, Reactor.FRAME_NO_FLUID, 0)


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
