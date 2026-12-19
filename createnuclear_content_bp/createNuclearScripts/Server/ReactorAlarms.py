# -*- coding: utf-8 -*-

from ..CreateSDK.Ecs import System, registerSystem
from ..QuModLibs.Server import levelId, serverApi
from ..Shared import Reactor
from ..Shared.ReactorComponents import ALARM_BEHAVIOURS, ALARM_COMPONENT, ALARM_COMPONENTS, decodePositions
from . import Advancements
from .EventListen import listenServerEvent

compFactory = serverApi.GetEngineCompFactory()
_alarms = {}


def _comp(dimensionId, pos):
    entity = _alarms.get((dimensionId, tuple(pos)))
    return entity.getComponent(ALARM_COMPONENT) if entity is not None else None


def setPowered(dimensionId, pos, powered, controller=None):
    comp = _comp(dimensionId, pos)
    if comp is not None and bool(comp.powered) != powered:
        comp.powered = powered
        if powered and controller is not None:
            Advancements.awardOwner(controller, "silence_the_core")


def update(alarmsText, dimensionId, danger, controller=None):
    for pos in decodePositions(alarmsText):
        setPowered(dimensionId, pos, danger, controller)


def _readRedstone(dimensionId, pos):
    state = compFactory.CreateRedStone(levelId).GetBlockPoweredState(tuple(pos), dimensionId)
    setPowered(dimensionId, pos, bool(state))


def _onStrengthChanged(args):
    if args.get("blockName") != Reactor.ALARM:
        return
    setPowered(args.get("dimensionId", 0), (args["posX"], args["posY"], args["posZ"]), (args.get("newStrength") or 0) > 0)


def register(ctx):
    ctx.ext.registerBlock(Reactor.ALARM, components=ALARM_COMPONENTS, behaviours=ALARM_BEHAVIOURS)

    @registerSystem("ServerWorld", priority=404)
    class CreateNuclearReactorAlarmSystem(System):
        requiredComponents = [ALARM_COMPONENT]

        def onEntityAdded(self, entity):
            super(CreateNuclearReactorAlarmSystem, self).onEntityAdded(entity)
            key = (entity.dimensionId, tuple(entity.blockPos))
            _alarms[key] = entity
            compFactory.CreateGame(levelId).AddTimer(0.05, _readRedstone, key[0], key[1])

        def onEntityRemoved(self, entity):
            _forget(entity)
            super(CreateNuclearReactorAlarmSystem, self).onEntityRemoved(entity)

        def onEntitySilentRemoved(self, entity):
            _forget(entity)
            super(CreateNuclearReactorAlarmSystem, self).onEntitySilentRemoved(entity)

    listenServerEvent("BlockStrengthChangedServerEvent", _onStrengthChanged)


def _forget(entity):
    key = (entity.dimensionId, tuple(entity.blockPos))
    if _alarms.get(key) is entity:
        del _alarms[key]
