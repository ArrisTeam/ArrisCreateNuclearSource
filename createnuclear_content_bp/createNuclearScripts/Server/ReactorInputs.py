# -*- coding: utf-8 -*-

import random

from ..CreateSDK.Behaviours import FluidHandlerBehaviour
from ..CreateSDK.ChunkParking import afterNativeWrite, isParked
from ..CreateSDK.Ecs import System, registerSystem
from ..CreateSDK.Log import diagnostic
from ..CreateSDK.Placements import CreativeMotorPlacement, _lookingDirection
from ..CreateSDK.ServerInteractions import _registerHandler
from ..CreateSDK.WorldFx import playWorldSound
from ..CreateSDK.Wrench import isShifting
from ..QuModLibs.Server import System as GameSystem, levelId, serverApi
from ..Shared import Reactor, ReactorInputs
from ..Shared.ReactorComponents import CONTROLLER_COMPONENT, FLUID_INPUT_COMPONENT, FLUID_INPUT_COMPONENTS
from .EventListen import listenServerEvent
from .UseCooldown import cooledDown

compFactory = serverApi.GetEngineCompFactory()
_enum = serverApi.GetMinecraftEnum()
_fluidInputs = {}
_parkedReadings = {}
_quiet = {}
_random = random.Random()
HOPPER = "minecraft:hopper"
_FACE_OFFSETS = {0: (0, -1, 0), 1: (0, 1, 0), 2: (0, 0, -1), 3: (0, 0, 1), 4: (-1, 0, 0), 5: (1, 0, 0)}
_OPPOSITE_FACES = {0: 1, 1: 0, 2: 3, 3: 2, 4: 5, 5: 4}


def fluidInputAt(dimensionId, pos):
    return _fluidInputs.get((dimensionId, tuple(pos)))


def _transferring(dimensionId, pos):
    from . import Reactor as ServerReactor
    return ServerReactor.transferring(dimensionId, pos)


def _outward(pos, dimensionId):
    states = compFactory.CreateBlockState(levelId).GetBlockStates(tuple(pos), dimensionId) or {}
    return ReactorInputs.outwardFacing(states.get("minecraft:facing_direction"))


def rodSlot(pos, dimensionId):
    item = compFactory.CreateItem(levelId).GetContainerItem(tuple(pos), ReactorInputs.ROD_SLOT, dimensionId) or {}
    count = int(item.get("count") or 0)
    return (item.get("newItemName") or "", count) if count > 0 else ("", 0)


def _writeRodSlot(pos, dimensionId, name, count):
    item = {"newItemName": name, "newAuxValue": 0, "count": count} if count > 0 else {}
    compFactory.CreateItem(levelId).SpawnItemToContainer(item, ReactorInputs.ROD_SLOT, tuple(pos), dimensionId)
    afterNativeWrite(tuple(pos), dimensionId)


def insertRods(pos, dimensionId, name, count, simulate=False):
    current, have = rodSlot(pos, dimensionId)
    accepted, newName, newCount = ReactorInputs.insertRods(current, have, name, count)
    if accepted > 0 and not simulate:
        _writeRodSlot(pos, dimensionId, newName, newCount)
    return accepted


def takeRods(pos, dimensionId, amount, simulate=False):
    current, have = rodSlot(pos, dimensionId)
    taken, name, left = ReactorInputs.takeRods(current, have, amount)
    if taken <= 0:
        return None
    if not simulate:
        _writeRodSlot(pos, dimensionId, name, left)
    return {"newItemName": current, "newAuxValue": 0, "count": taken}


def _rodFace(containerPos, dimensionId, fromDirection):
    return (not _transferring(dimensionId, containerPos)
            and (fromDirection is None or fromDirection == _outward(containerPos, dimensionId)))


def _funnelHandler(base):
    class CreateNuclearRodInputFunnelHandler(base):

        acceptsExtractDirection = True

        def isContainer(self, containerPos, dimensionId, itemComp):
            return True

        def insertItem(self, containerPos, dimensionId, itemDict, itemComp, simulate=False, fromDirection=None):
            if not _rodFace(containerPos, dimensionId, fromDirection):
                return 0
            item = itemDict or {}
            return insertRods(containerPos, dimensionId, item.get("newItemName"), item.get("count", 0), simulate)

        def extractItem(self, containerPos, dimensionId, itemComp, amount=1, simulate=False, fromDirection=None):
            if not _rodFace(containerPos, dimensionId, fromDirection):
                return {}
            return takeRods(containerPos, dimensionId, amount, simulate) or {}

    return CreateNuclearRodInputFunnelHandler()


def _controllerComp(comp):
    entity = comp.entity
    if not comp.controller or entity is None:
        return None
    try:
        controllerPos = tuple(int(value) for value in comp.controller.split(","))
    except ValueError:
        return None
    from . import Reactor as ServerReactor

    pos, dimensionId = tuple(entity.blockPos), entity.dimensionId
    controller = ServerReactor.controllers().get((dimensionId, controllerPos))
    if controller is not None:
        found = controller.getComponent(CONTROLLER_COMPONENT)
        return found if Reactor.inBounds(ServerReactor.structureBox(found, controllerPos), pos) else None
    parked = Reactor.inScanRange(controllerPos, pos) and isParked(controllerPos, dimensionId) and (
        compFactory.CreateBlockInfo(levelId).GetBlockNew(controllerPos, dimensionId) or {}).get("name") == Reactor.CONTROLLER
    return False if parked else None


def insertFluid(comp, fluid, amount, simulate=False):
    if comp is None or amount <= 0 or not fluid:
        return 0
    if comp.entity is not None and _transferring(comp.entity.dimensionId, comp.entity.blockPos):
        return 0
    controller = _controllerComp(comp)
    if controller is False or (controller is not None and controller.fluidLock not in ("", fluid)):
        return 0
    accepted = min(int(amount), ReactorInputs.fluidSpace(comp.fluid, comp.amount, comp.capacity, fluid))
    if accepted > 0 and not simulate:
        comp.fluid = fluid
        comp.amount = int(comp.amount or 0) + accepted
        if controller is not None and not controller.fluidLock:
            controller.fluidLock = fluid
    return accepted


def extractFluid(comp, fluid, amount, simulate=False, quiet=False):
    if comp is None or amount <= 0 or not comp.fluid or (fluid and fluid != comp.fluid):
        return 0
    if comp.entity is not None and _transferring(comp.entity.dimensionId, comp.entity.blockPos):
        return 0
    given = min(int(amount), int(comp.amount or 0))
    if given > 0 and not simulate:
        if quiet and given < int(comp.amount) and comp.entity is not None:
            comp._data["amount"] = int(comp.amount) - given
            _quiet.setdefault(comp.entity.id, [comp, 0])
            return given
        comp.amount = int(comp.amount) - given
        if comp.amount <= 0:
            comp.amount, comp.fluid = 0, ""
            controller = _controllerComp(comp)
            if controller:
                controller.fluidLock = ""
    return given


def _settleQuiet():
    for entityId, record in list(_quiet.items()):
        record[1] += 1
        if record[1] >= record[0].SYNC_INTERVAL:
            del _quiet[entityId]
            record[0]._markDirty("amount")


class CreateNuclearReactorFluidInputBehaviour(FluidHandlerBehaviour):

    def __init__(self, entity):
        super(CreateNuclearReactorFluidInputBehaviour, self).__init__(entity)
        self.setInsertHandler(self._insert)
        self.setExtractHandler(self._extract)
        self.setContentsHandler(self._contents)
        self.setConnectionFilter(self._canConnectFrom)

    def _comp(self):
        return self.entity.getComponent(FLUID_INPUT_COMPONENT)

    def _canConnectFrom(self, side):
        return side == _outward(self.entity.blockPos, self.entity.dimensionId)

    def _insert(self, fluidName, amount, simulate, aux):
        return 0 if aux else insertFluid(self._comp(), fluidName, amount, simulate)

    def _extract(self, fluidName, amount, simulate):
        return extractFluid(self._comp(), fluidName, amount, simulate)

    def _contents(self):
        comp = self._comp()
        if comp is None or not comp.fluid or comp.amount <= 0:
            return []
        return [{"fluid": comp.fluid, "amount": int(comp.amount), "aux": 0, "nbt": None}]


def _gameType(playerId):
    return compFactory.CreateGame(levelId).GetPlayerGameType(playerId)


def _setCarried(playerId, item):
    itemComp = compFactory.CreateItem(playerId)
    itemComp.SetPlayerAllItems({(_enum.ItemPosType.INVENTORY, itemComp.GetSelectSlotId()): item})


def _setCarriedCount(playerId, count):
    itemComp = compFactory.CreateItem(playerId)
    itemComp.SetInvItemNum(itemComp.GetSelectSlotId(), max(0, count))


def _give(playerId, item, dimensionId):
    if not compFactory.CreateItem(playerId).SpawnItemToPlayerInv(item, playerId):
        pos = compFactory.CreatePos(playerId).GetFootPos()
        GameSystem.CreateEngineItemEntity(item, dimensionId, pos)


def _onTryPutRod(args):
    if args.get("collectionName") == ReactorInputs.ROD_CONTAINER \
            and not ReactorInputs.isRod((args.get("itemDict") or {}).get("newItemName")):
        args["cancel"] = True


def _onTryAddRod(args):
    _onTryPutRod(args)


def _rodInputOf(args):
    pos, dimensionId = (args["x"], args["y"], args["z"]), args.get("dimension", 0)
    block = compFactory.CreateBlockInfo(levelId).GetBlockNew(pos, dimensionId) or {}
    return block.get("name") == Reactor.ROD_INPUT, pos, dimensionId


def _onHopperPush(args):
    isRodInput, pos, dimensionId = _rodInputOf(args)
    if not isRodInput:
        return
    outward = _outward(pos, dimensionId)
    if (_transferring(dimensionId, pos) or outward is None
            or not ReactorInputs.isRod((args.get("itemDict") or {}).get("newItemName"))):
        args["cancel"] = True
        return
    offset = _FACE_OFFSETS[outward]
    neighbor = (pos[0] + offset[0], pos[1] + offset[1], pos[2] + offset[2])
    block = compFactory.CreateBlockInfo(levelId).GetBlockNew(neighbor, dimensionId) or {}
    states = {}
    if block.get("name") == HOPPER:
        states = compFactory.CreateBlockState(levelId).GetBlockStates(neighbor, dimensionId) or {}
    if states.get("facing_direction") != _OPPOSITE_FACES[outward]:
        args["cancel"] = True


def _onHopperPull(args):
    isRodInput, pos, dimensionId = _rodInputOf(args)
    if isRodInput and (_transferring(dimensionId, pos)
                       or _outward(pos, dimensionId) != ReactorInputs.FACING_INTS["down"]):
        args["cancel"] = True


def _bucketSound(entity, fluid, amountAfter, emptying):
    sounds = ReactorInputs.BUCKET_SOUNDS.get(fluid)
    if not sounds:
        return
    pos = entity.blockPos
    playWorldSound(sounds[0 if emptying else 1], (pos[0] + 0.5, pos[1] + 0.5, pos[2] + 0.5), entity.dimensionId,
                   ReactorInputs.BUCKET_SOUND_VOLUME, ReactorInputs.bucketPitch(int(amountAfter or 0), _random.random()))


def _swapBucket(entity, comp, name):
    amount = ReactorInputs.BUCKET_AMOUNT
    fluid = ReactorInputs.BUCKETS.get(name)
    if fluid is not None:
        if insertFluid(comp, fluid, amount, simulate=True) < amount:
            return None
        insertFluid(comp, fluid, amount)
        _bucketSound(entity, fluid, comp.amount, True)
        return {"newItemName": ReactorInputs.EMPTY_BUCKET, "newAuxValue": 0, "count": 1}
    fluid = comp.fluid
    if fluid not in ReactorInputs.FILLED_BUCKETS or comp.amount < amount:
        return None
    extractFluid(comp, fluid, amount)
    _bucketSound(entity, fluid, comp.amount, False)
    return {"newItemName": ReactorInputs.FILLED_BUCKETS[fluid], "newAuxValue": 0, "count": 1}


def _exchangeBucket(playerId, pos, dimensionId, held):
    entity = fluidInputAt(dimensionId, pos)
    comp = entity.getComponent(FLUID_INPUT_COMPONENT) if entity is not None else None
    gameType = _gameType(playerId)
    if comp is None or gameType == _enum.GameType.Spectator or not cooledDown(playerId):
        return
    swapped = _swapBucket(entity, comp, held["newItemName"])
    if swapped is None or gameType == _enum.GameType.Creative:
        return
    count = int(held.get("count", 1))
    if count <= 1:
        _setCarried(playerId, swapped)
    else:
        _setCarriedCount(playerId, count - 1)
        _give(playerId, swapped, dimensionId)


def _takesBucket(ctx):
    return ctx.blockName == Reactor.FLUID_INPUT and not ctx.sneaking and ReactorInputs.isBucket(ctx.handItemName)


def _onBucketSent(ctx):
    dimensionId = compFactory.CreateDimension(ctx.playerId).GetEntityDimensionId()
    _exchangeBucket(ctx.playerId, ctx.blockPos, dimensionId, ctx.handItem)
    return True


def _onFluidInputUse(args):
    if args.get("blockName") != Reactor.FLUID_INPUT:
        return
    held = args.get("itemDict") or {}
    if not ReactorInputs.isBucket(held.get("newItemName")):
        return
    if isShifting(args["entityId"]):
        _pourBeside(args)
        return
    args["ret"] = True
    _exchangeBucket(args["entityId"], (args["x"], args["y"], args["z"]), args.get("dimensionId", 0), held)


def _pourBeside(args):
    if args.get("ret"):
        return
    from .Fluids import useBucket

    beside = dict(args, blockName=None)
    useBucket(beside)
    args["ret"] = bool(beside.get("ret"))


def _onDeployerUse(ctx):
    name = (ctx.held() or {}).get("newItemName")
    if not ReactorInputs.isBucket(name):
        return False
    entity = fluidInputAt(ctx.dimensionId, ctx.pos)
    comp = entity.getComponent(FLUID_INPUT_COMPONENT) if entity is not None else None
    if comp is None:
        return True
    swapped = _swapBucket(entity, comp, name)
    if swapped is not None:
        ctx.take(1)
        if not ctx.give(swapped):
            from .Drops import dropItemStack

            dropItemStack(swapped, ctx.dimensionId, tuple(ctx.pos))
    return True


def _coolantReading(blockPos, dimensionId):
    entity = fluidInputAt(dimensionId, blockPos)
    comp = entity.getComponent(FLUID_INPUT_COMPONENT) if entity is not None else None
    return _readingOf(comp) if comp is not None else _parkedReadings.get((dimensionId, tuple(blockPos)))


def _readingOf(comp):
    return int(comp.amount or 0) // ReactorInputs.BUCKET_AMOUNT, 0, int(comp.capacity or 0) // ReactorInputs.BUCKET_AMOUNT


class _InputPlacement(CreativeMotorPlacement):

    def onPlace(self, args):
        aux = compFactory.CreateBlockState(levelId).GetBlockAuxValueFromStates(
            self.BLOCK_ID, {"minecraft:facing_direction": _lookingDirection(args)})
        if aux is not None and aux >= 0:
            args["auxData"] = aux


class CreateNuclearRodInputPlacement(_InputPlacement):
    BLOCK_ID = Reactor.ROD_INPUT


class CreateNuclearFluidInputPlacement(_InputPlacement):
    BLOCK_ID = Reactor.FLUID_INPUT


def _registerMachines(ctx):
    if ctx.hasCapability("deployer_block_use"):
        _report("deployer use", ctx.ext.deployers.registerBlockUse(Reactor.FLUID_INPUT, _onDeployerUse))
    if ctx.hasCapability("threshold_targets"):
        _report("threshold target", ctx.ext.redstone.registerThresholdTarget(Reactor.FLUID_INPUT, _coolantReading,
                                                                              unit=ReactorInputs.BUCKET_UNIT))


def _report(what, result):
    if not (result or {}).get("ok"):
        diagnostic("reactor input %s not registered: %s" % (what, (result or {}).get("error")))


def register(ctx):
    _quiet.clear()
    _parkedReadings.clear()
    ext = ctx.ext
    ext.registerBlock(Reactor.FLUID_INPUT, components=FLUID_INPUT_COMPONENTS,
                      behaviours=[(CreateNuclearReactorFluidInputBehaviour,)])
    _registerMachines(ctx)

    @registerSystem("ServerWorld", priority=402)
    class CreateNuclearReactorFluidInputSystem(System):
        requiredComponents = [FLUID_INPUT_COMPONENT]

        def onEntityAdded(self, entity):
            super(CreateNuclearReactorFluidInputSystem, self).onEntityAdded(entity)
            _fluidInputs[(entity.dimensionId, tuple(entity.blockPos))] = entity
            _parkedReadings.pop((entity.dimensionId, tuple(entity.blockPos)), None)

        def onEntityRemoved(self, entity):
            _quiet.pop(entity.id, None)
            _forget(_fluidInputs, entity)
            super(CreateNuclearReactorFluidInputSystem, self).onEntityRemoved(entity)

        def onEntitySilentRemoved(self, entity):
            if _quiet.pop(entity.id, None) is not None:
                self._world.persistEntity(entity, onlyDirty=True)
            comp = entity.getComponent(FLUID_INPUT_COMPONENT)
            if comp is not None:
                _parkedReadings[(entity.dimensionId, tuple(entity.blockPos))] = _readingOf(comp)
            _forget(_fluidInputs, entity)
            super(CreateNuclearReactorFluidInputSystem, self).onEntitySilentRemoved(entity)

        def update(self, dt=0):
            if _quiet:
                _settleQuiet()

    if ext.hasCapability("funnel_containers"):
        _report("rod funnel handler", ext.registerFunnelContainer(
            Reactor.ROD_INPUT, _funnelHandler(ext.FunnelContainerHandler), "container"))
    listenServerEvent("PlayerTryPutCustomContainerItemServerEvent", _onTryPutRod)
    listenServerEvent("PlayerTryAddCustomContainerItemServerEvent", _onTryAddRod)
    listenServerEvent("ItemPushInCustomContainerServerEvent", _onHopperPush)
    listenServerEvent("ItemPullOutCustomContainerServerEvent", _onHopperPull)
    _registerHandler(0, _takesBucket, _onBucketSent)
    listenServerEvent("ServerItemUseOnEvent", _onFluidInputUse)


def _forget(index, entity):
    key = (entity.dimensionId, tuple(entity.blockPos))
    if index.get(key) is entity:
        del index[key]
