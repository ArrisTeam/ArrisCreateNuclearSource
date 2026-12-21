# -*- coding: utf-8 -*-

from ..CreateSDK.PlacementHelpers import IPlacementHelper, PlacementOffset, getRegistry, isReplaceableName
from ..CreateSDK.Placements import CreativeMotorPlacement, _preferredFacing
from ..QuModLibs.Server import levelId, serverApi
from ..Shared import Reactor, ReactorHeat, ReactorInputs
from ..Shared.ReactorComponents import (OUTPUT_BEHAVIOURS, OUTPUT_COMPONENT, OUTPUT_COMPONENTS, OUTPUT_STRESS_PER_RPM,
                                        decodePositions)

compFactory = serverApi.GetEngineCompFactory()
NEGATIVE_FACINGS = ("down", "north", "west")
SHAFT = "create:shaft"
_targets = {}
_entities = {}
_ext = [None]


class CreateNuclearOutputShaftHelper(IPlacementHelper):

    def getItemPredicate(self):
        return [SHAFT]

    def getStatePredicate(self):
        return [Reactor.OUTPUT]

    def getOffset(self, playerId, pos, blockName, blockAuxValue, face, clickPos, itemDict, dimensionId):
        states = compFactory.CreateBlockState(levelId).GetBlockStates(tuple(pos), dimensionId) or {}
        target = Reactor.outputShaftTarget(tuple(pos), states.get("minecraft:facing_direction"))
        if target is None:
            return PlacementOffset.fail()
        block = compFactory.CreateBlockInfo(levelId).GetBlockNew(target[0], dimensionId) or {}
        if block and not isReplaceableName(block.get("name", "")):
            return PlacementOffset.fail()
        return PlacementOffset.success(target[0], SHAFT, axis=target[1])


class CreateNuclearReactorOutputPlacement(CreativeMotorPlacement):

    BLOCK_ID = Reactor.OUTPUT

    def onPlace(self, args):
        facing = self.placementFacing(args, _preferredFacing(args))
        aux = compFactory.CreateBlockState(levelId).GetBlockAuxValueFromStates(
            Reactor.OUTPUT, {"minecraft:facing_direction": ReactorInputs.OPPOSITE6[facing]})
        if aux is not None and aux >= 0:
            args["auxData"] = aux


def _jeFacingPositive(pos, dimensionId):
    states = compFactory.CreateBlockState(levelId).GetBlockStates(tuple(pos), dimensionId) or {}
    return states.get("minecraft:facing_direction") in NEGATIVE_FACINGS


def _provider(dimensionId, pos):
    key = (dimensionId, tuple(pos))

    def speed():
        target = _targets.get(key, 0)
        if not target:
            return 0.0
        return float(target if _jeFacingPositive(pos, dimensionId) else -target)

    return speed


def _showSpeed(entity, key):
    producer = entity.getComponent("StressProducerComponent") if entity is not None else None
    if producer is not None:
        speed = _provider(key[0], key[1])()
        if producer.generatedSpeed != speed:
            producer.generatedSpeed = speed


def setSpeed(dimensionId, pos, speed):
    key = (dimensionId, tuple(pos))
    if key not in _targets or _targets[key] == speed:
        return
    _targets[key] = speed
    entity = _entities.get(key)
    comp = entity.getComponent(OUTPUT_COMPONENT) if entity is not None else None
    if comp is not None:
        comp.speed = speed
    _showSpeed(entity, key)
    _ext[0].kinetics.requestGeneratorUpdate(tuple(pos), dimensionId)


def apply(outputsText, dimensionId, heat):
    positions = decodePositions(outputsText)
    for pos, speed in zip(positions, ReactorHeat.outputSpeeds(heat, len(positions))):
        setSpeed(dimensionId, pos, speed)


def stop(outputsText, dimensionId):
    for pos in decodePositions(outputsText):
        setSpeed(dimensionId, pos, 0)


def _forget(entity):
    key = (entity.dimensionId, tuple(entity.blockPos))
    _targets.pop(key, None)
    if _entities.get(key) is entity:
        del _entities[key]


def register(ctx):
    from ..CreateSDK.Ecs import System, registerSystem

    ext = _ext[0] = ctx.ext
    ext.registerBlock(Reactor.OUTPUT, components=OUTPUT_COMPONENTS, behaviours=OUTPUT_BEHAVIOURS)
    getRegistry().register(CreateNuclearOutputShaftHelper())

    @registerSystem("ServerWorld", priority=403)
    class CreateNuclearReactorOutputSystem(System):
        requiredComponents = [OUTPUT_COMPONENT]

        def onEntityAdded(self, entity):
            super(CreateNuclearReactorOutputSystem, self).onEntityAdded(entity)
            pos, dimensionId = tuple(entity.blockPos), entity.dimensionId
            comp = entity.getComponent(OUTPUT_COMPONENT)
            _entities[(dimensionId, pos)] = entity
            _targets[(dimensionId, pos)] = int(comp.speed or 0) if comp is not None else 0
            ext.kinetics.setSpeedProvider(pos, dimensionId, _provider(dimensionId, pos))
            ext.kinetics.setStressCapacity(pos, dimensionId, OUTPUT_STRESS_PER_RPM)
            _showSpeed(entity, (dimensionId, pos))

        def onEntityRemoved(self, entity):
            _forget(entity)
            super(CreateNuclearReactorOutputSystem, self).onEntityRemoved(entity)

        def onEntitySilentRemoved(self, entity):
            _forget(entity)
            super(CreateNuclearReactorOutputSystem, self).onEntitySilentRemoved(entity)
