# -*- coding: utf-8 -*-

from ..CreateSDK.Ecs import System, registerSystem
from ..QuModLibs.Server import levelId, serverApi
from ..Shared import Reactor, ReactorBlueprint, ReactorDisplay, ReactorHeat, ReactorInputs, Settings
from ..Shared.ReactorClock import Clock
from ..Shared.ReactorComponents import CONTROLLER_COMPONENT, FLUID_INPUT_COMPONENT, decodePositions
from . import Reactor as ServerReactor
from . import IrradiatedLand, NuclearExplosion, ReactorAlarms, ReactorFrames, ReactorNotify, ReactorOutputs, WorldSettings
from .ReactorInputs import extractFluid, fluidInputAt, rodSlot, takeRods

compFactory = serverApi.GetEngineCompFactory()
NOTICE_KEY = "createnuclear.notification.reactor."
SECONDS_KEY = "createnuclear.generic.unit.seconds"
CYCLE_SAVE_PERIOD = 20
ROD_READ_PERIOD = 4
IDLE_ROD_READ_PERIOD = 20
DISPLAY_PERIOD = 4
_states = {}
_tick = [0]


class _RunState(Clock):
    def __init__(self, comp):
        Clock.__init__(self, comp.cycle, comp.heat, comp.thermal)
        self.exploding = False
        self.rods = None
        self.shown = None

    def displayDue(self, gameTick, fluid):
        if self.shown is not None and self.shown[1] == fluid and gameTick - self.shown[0] < DISPLAY_PERIOD:
            return False
        self.shown = (gameTick, fluid)
        return True


def stateOf(entity):
    return _states.get(entity.id)


def _componentAt(entity, name):
    return entity.getComponent(name) if entity is not None else None


def _rodCounts(comp, dimensionId, state, gameTick):
    cached = state.rods if state is not None else None
    key, period = (comp.rodInputs, bool(comp.pattern)), ROD_READ_PERIOD if comp.pattern else IDLE_ROD_READ_PERIOD
    if cached is not None and cached[0] == key and gameTick - cached[1] < period:
        return dict(cached[2])
    available = {}
    for pos in decodePositions(comp.rodInputs):
        rod, count = rodSlot(pos, dimensionId)
        if ReactorInputs.isRod(rod):
            available[rod] = available.get(rod, 0) + count
    if state is not None:
        state.rods = (key, gameTick, dict(available))
    return available


def readInputs(comp, dimensionId, state=None, gameTick=0):
    available = _rodCounts(comp, dimensionId, state, gameTick)
    fluidPositions = decodePositions(comp.fluidInputs)
    tanks = [tank for tank in (_componentAt(fluidInputAt(dimensionId, pos), FLUID_INPUT_COMPONENT)
                               for pos in fluidPositions) if tank is not None]
    fluid = ReactorHeat.coolantOf([tank.fluid for tank in tanks if tank.fluid and tank.amount > 0])
    amount = sum(int(tank.amount) for tank in tanks if tank.fluid == fluid) if fluid else 0
    return available, fluid, amount, tanks, len(fluidPositions)


def _inputsAway(comp, dimensionId):
    # A player can select just a port without selecting its controller.
    if any(ServerReactor.transferring(dimensionId, pos) for pos in decodePositions(comp.rodInputs)):
        return True
    for pos in decodePositions(comp.fluidInputs):
        if ServerReactor.transferring(dimensionId, pos):
            return True
        if fluidInputAt(dimensionId, pos) is None and (
                (compFactory.CreateBlockInfo(levelId).GetBlockNew(pos, dimensionId) or {}).get("name") == Reactor.FLUID_INPUT
                or not ServerReactor.chunkLoaded(pos, dimensionId)):
            return True
    return False


def _writeDisplay(comp, available, tanks):
    fluids = {}
    for tank in tanks:
        if tank.fluid and tank.amount > 0:
            fluids[tank.fluid] = fluids.get(tank.fluid, 0) + int(tank.amount)
    display = ReactorDisplay.encode(available, fluids, sum(int(tank.capacity) for tank in tanks))
    if comp.display != display:
        comp.display = display


def _drainFluid(remaining, tanks):
    for tank in tanks:
        if remaining <= 0:
            break
        if tank.fluid and tank.amount > 0:
            remaining -= extractFluid(tank, tank.fluid, min(remaining, int(tank.amount)), quiet=True)


def _consumeRod(comp, dimensionId, item):
    for pos in decodePositions(comp.rodInputs):
        if rodSlot(pos, dimensionId)[0] == item:
            takeRods(pos, dimensionId, 1)
            return


def _setActive(comp, pos, dimensionId, active):
    if bool(comp.active) != active:
        comp.active = active
        ServerReactor.setControllerStates(pos, dimensionId, active=active)


def _sendNotice(pos, notice):
    key, color, seconds = notice
    parts = [NOTICE_KEY + key]
    if seconds is not None:
        parts += [("text", str(seconds)), SECONDS_KEY]
    ReactorNotify.actionbar(pos, color, parts)


def _explode(comp, pos, dimensionId):
    ReactorNotify.title(pos, "dark_red", [NOTICE_KEY + "destroyed"], [NOTICE_KEY + "meltdown_finished"], (10, 60, 20))
    fuel = ReactorBlueprint.counts(comp.pattern)[0] if comp.pattern else 0
    size = ReactorHeat.explosionSize(comp.size, fuel)
    pattern, comp.pattern = comp.pattern, ""
    if pattern:
        from .Drops import dropItemStack

        dropItemStack(ReactorBlueprint.blueprintItem(pattern, comp.blueprintData), dimensionId, pos)
    NuclearExplosion.detonate(pos, dimensionId, size)
    compFactory.CreateBlockInfo(levelId).SetBlockNew(pos, {"name": "minecraft:air", "aux": 0}, 0, dimensionId)
    if WorldSettings.enabled(Settings.NUKE_IRRADIATES_LAND):
        IrradiatedLand.irradiate(pos, dimensionId, size)


def _run(comp, pos, dimensionId, state, gameTick):
    pattern = comp.pattern
    available, fluid, amount, tanks, fluidInputCount = readInputs(comp, dimensionId, state, gameTick)
    if state.displayDue(gameTick, fluid):
        _writeDisplay(comp, available, tanks)
        ReactorFrames.update(comp, pos, dimensionId, tanks)
    heat, running, debit, consumed, output = state.advance(
        pattern, comp.assembled, comp.size, available, fluidInputCount, fluid, amount, comp.outputs, gameTick)
    _setActive(comp, pos, dimensionId, running)
    _drainFluid(debit, tanks)
    for item in consumed:
        _consumeRod(comp, dimensionId, item)
    if consumed:
        state.rods = None
    if consumed or gameTick % CYCLE_SAVE_PERIOD == 0:
        _checkpoint(comp, state)
    if output is not None:
        ReactorOutputs.apply(comp.outputs, dimensionId, output)
    return heat


def _checkpoint(comp, state):
    cycle, thermal = state.cycle.encode(), state.encode()
    if cycle != comp.cycle:
        comp.cycle = cycle
    if thermal != comp.thermal:
        comp.thermal = thermal


def tickController(entity, gameTick):
    comp = entity.getComponent(CONTROLLER_COMPONENT)
    if comp is None:
        return
    state = _states.get(entity.id)
    pos, dimensionId = tuple(entity.blockPos), entity.dimensionId
    if ServerReactor.transferring(dimensionId, pos):
        if state is not None:
            _checkpoint(comp, state)
            _states.pop(entity.id, None)
        return
    if state is None:
        if not (comp.assembled or comp.heat or comp.active or comp.alarms or comp.fluidInputs or comp.outputs):
            return
        state = _states[entity.id] = _RunState(comp)
    if state.exploding or (comp.assembled and not comp.registeredAt) or _inputsAway(comp, dimensionId):
        return
    heat = int(comp.heat or 0) if comp.pattern else 0
    danger = ReactorHeat.isDanger(heat, comp.size)
    ReactorAlarms.update(comp.alarms, dimensionId, danger, comp)
    status, notice = state.meltdown.tick(danger, gameTick)
    if notice is not None:
        _sendNotice(pos, notice)
    if status == ReactorHeat.MeltdownMonitor.EXPLODE:
        state.exploding = True
        _explode(comp, pos, dimensionId)
        return
    heat = _run(comp, pos, dimensionId, state, gameTick)
    if int(comp.heat or 0) != heat:
        comp.heat = heat


def register(_ctx):
    @registerSystem("ServerWorld", priority=410)
    class CreateNuclearReactorRuntimeSystem(System):

        requiredComponents = [CONTROLLER_COMPONENT]

        def update(self, dt=0):
            _tick[0] += 1
            for entity in list(self._matchedEntities):
                if entity.active:
                    tickController(entity, _tick[0])

        def onEntityRemoved(self, entity):
            _states.pop(entity.id, None)
            super(CreateNuclearReactorRuntimeSystem, self).onEntityRemoved(entity)

        def onEntitySilentRemoved(self, entity):
            _states.pop(entity.id, None)
            super(CreateNuclearReactorRuntimeSystem, self).onEntitySilentRemoved(entity)
