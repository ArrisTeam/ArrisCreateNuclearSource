# -*- coding: utf-8 -*-

from ..CreateSDK.DeployerRules import registerRule
from ..CreateSDK.Placements import CreativeMotorPlacement, _preferredFacing
from ..QuModLibs.Server import levelId, serverApi
from ..Shared import Reactor, ReactorHeat, ReactorInputs
from ..Shared.ReactorComponents import (OUTPUT_BEHAVIOURS, OUTPUT_COMPONENT, OUTPUT_COMPONENTS, OUTPUT_STRESS_PER_RPM,
                                        decodePositions)
from . import Reactor as ServerReactor

compFactory = serverApi.GetEngineCompFactory()
NEGATIVE_FACINGS = (0, 2, 4)
_outputs = {}
_halted = set()
_unseen = {}
_ext = [None]


class CreateNuclearReactorOutputPlacement(CreativeMotorPlacement):

    BLOCK_ID = Reactor.OUTPUT

    def onPlace(self, args):
        facing = self.placementFacing(args, _preferredFacing(args))
        aux = compFactory.CreateBlockState(levelId).GetBlockAuxValueFromStates(
            Reactor.OUTPUT, {"minecraft:facing_direction": ReactorInputs.OPPOSITE6[facing]})
        if aux is not None and aux >= 0:
            args["auxData"] = aux


class _Output(object):

    def __init__(self, entity, speed):
        self.entity, self.speed = entity, speed
        self.record, self.facing, self.producer = [entity.getComponent(name) for name in (
            OUTPUT_COMPONENT, "SixFacingComponent", "StressProducerComponent")]

    def generated(self):
        return float(-self.speed if self.speed and self.facing.facing in NEGATIVE_FACINGS else self.speed)

    def give(self, speed):
        changed, self.speed = self.speed != speed, speed
        if self.record.speed != speed:
            self.record.speed = speed
        generated = self.generated()
        if self.producer.generatedSpeed != generated:
            self.producer.generatedSpeed = generated
        return changed


def setSpeed(dimensionId, pos, speed):
    key = (dimensionId, tuple(pos))
    output = _outputs.get(key)
    if output is None:
        (_halted.discard if speed else _halted.add)(key)
    elif output.give(speed):
        _ext[0].kinetics.requestGeneratorUpdate(key[1], dimensionId)


def apply(outputsText, dimensionId, heat):
    positions = decodePositions(outputsText)
    for pos, speed in zip(positions, ReactorHeat.outputSpeeds(heat, len(positions))):
        setSpeed(dimensionId, pos, speed)


def stop(outputsText, dimensionId):
    for pos in decodePositions(outputsText):
        setSpeed(dimensionId, pos, 0)


def _stopUnclaimed():
    for key, wait in list(_unseen.items()):
        if wait > 0:
            _unseen[key] = wait - 1
            continue
        dimensionId, pos = key
        claimed = _outputs[key].speed != 0 and ServerReactor.outputClaimed(pos, dimensionId)
        if claimed is None:
            _unseen[key] = ServerReactor.POLL_TICKS
            continue
        del _unseen[key]
        if not claimed:
            setSpeed(dimensionId, pos, 0)


def _remember(entity):
    key = dimensionId, pos = entity.dimensionId, tuple(entity.blockPos)
    speed = 0 if key in _halted else int(entity.getComponent(OUTPUT_COMPONENT).speed or 0)
    _halted.discard(key)
    output = _outputs[key] = _Output(entity, speed)
    _ext[0].kinetics.setSpeedProvider(pos, dimensionId, output.generated)
    _ext[0].kinetics.setStressCapacity(pos, dimensionId, OUTPUT_STRESS_PER_RPM)
    output.give(speed)
    _unseen[key] = ServerReactor.SETTLE_TICKS + sum(pos) % ServerReactor.POLL_TICKS


def _forget(entity):
    key = (entity.dimensionId, tuple(entity.blockPos))
    output = _outputs.get(key)
    if output is not None and output.entity is entity:
        del _outputs[key]
        _unseen.pop(key, None)


def register(ctx):
    from ..CreateSDK.Ecs import System, registerSystem

    ext = _ext[0] = ctx.ext
    ext.registerBlock(Reactor.OUTPUT, components=OUTPUT_COMPONENTS, behaviours=OUTPUT_BEHAVIOURS)
    if registerRule:
        registerRule(Reactor.OUTPUT)

    @registerSystem("ServerWorld", priority=10)
    class CreateNuclearReactorOutputSystem(System):

        requiredComponents = [OUTPUT_COMPONENT, "SixFacingComponent", "StressProducerComponent"]

        def onEntityAdded(self, entity):
            super(CreateNuclearReactorOutputSystem, self).onEntityAdded(entity)
            _remember(entity)

        def update(self, dt=0):
            _stopUnclaimed()

        def onEntityRemoved(self, entity):
            _forget(entity)
            super(CreateNuclearReactorOutputSystem, self).onEntityRemoved(entity)

        def onEntitySilentRemoved(self, entity):
            _forget(entity)
            super(CreateNuclearReactorOutputSystem, self).onEntitySilentRemoved(entity)
