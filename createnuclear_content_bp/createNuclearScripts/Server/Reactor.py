# -*- coding: utf-8 -*-

from ..CreateSDK.Ecs import System, registerSystem
from ..CreateSDK.RemovalGuard import isGuardedRemoval
from ..QuModLibs.Server import levelId, serverApi
from ..Shared import Reactor, ReactorBlueprint, ReactorHeat, ReactorInputs
from ..Shared.ReactorComponents import (CONTROLLER_BEHAVIOURS, CONTROLLER_COMPONENT, CONTROLLER_COMPONENTS,
                                        FLUID_INPUT_COMPONENT, decodePositions, encodePositions)
from . import Advancements, ReactorFrames, ReactorNotify
from .EventListen import listenServerEvent
from .UseCooldown import cooledDown

compFactory = serverApi.GetEngineCompFactory()
_itemPos = serverApi.GetMinecraftEnum().ItemPosType
RECYCLED_SECONDS = 0.1
REINFORCED_GLASS = "createnuclear:reinforced_glass"
_controllers = {}
_recycled = {}


def register(ctx):
    ctx.ext.registerBlock(Reactor.CONTROLLER, components=CONTROLLER_COMPONENTS, behaviours=CONTROLLER_BEHAVIOURS)

    @registerSystem("ServerWorld", priority=400)
    class CreateNuclearReactorSystem(System):

        requiredComponents = [CONTROLLER_COMPONENT]

        def onEntityAdded(self, entity):
            super(CreateNuclearReactorSystem, self).onEntityAdded(entity)
            _controllers[(entity.dimensionId, tuple(entity.blockPos))] = entity

        def onEntityRemoved(self, entity):
            _stashRecycled(entity)
            _forget(entity)
            super(CreateNuclearReactorSystem, self).onEntityRemoved(entity)

        def onEntitySilentRemoved(self, entity):
            _forget(entity)
            super(CreateNuclearReactorSystem, self).onEntitySilentRemoved(entity)

    listenServerEvent("EntityPlaceBlockAfterServerEvent", _onPlaced)
    listenServerEvent("BlockRemoveServerEvent", _onRemoved)
    listenServerEvent("BlockNeighborChangedServerEvent", _onNeighborChanged)
    listenServerEvent("ServerBlockUseEvent", _onControllerUse)


def controllers():
    return _controllers


def _forget(entity):
    key = (entity.dimensionId, tuple(entity.blockPos))
    if _controllers.get(key) is entity:
        del _controllers[key]


def _stashRecycled(entity):
    comp = entity.getComponent(CONTROLLER_COMPONENT)
    if comp is None or not (comp.pattern or comp.assembled):
        return
    key = (entity.dimensionId, tuple(entity.blockPos))
    _recycled[key] = (comp.pattern, bool(comp.assembled))
    compFactory.CreateGame(levelId).AddTimer(RECYCLED_SECONDS, _recycled.pop, key, None)


def _later(fn, *args):
    compFactory.CreateGame(levelId).AddTimer(0.0, fn, *args)


def _blockName(pos, dimensionId):
    return (compFactory.CreateBlockInfo(levelId).GetBlockNew(pos, dimensionId) or {}).get("name")


def _notify(pos, dimensionId, key, sound):
    ReactorNotify.actionbar(pos, "gold", [key])
    ReactorNotify.playSound(pos, dimensionId, sound)


def setControllerStates(pos, dimensionId, **values):
    blockState = compFactory.CreateBlockState(levelId)
    states = blockState.GetBlockStates(pos, dimensionId)
    if not states:
        return
    changed = False
    for key, value in values.items():
        name = "createnuclear:" + key
        if name in states and states[name] != value:
            states[name] = value
            changed = True
    if changed:
        blockState.SetBlockStates(pos, states, dimensionId)


def _structureAt(pos, dimensionId):
    def blockAt(rel):
        return _blockName((pos[0] + rel[0], pos[1] + rel[1], pos[2] + rel[2]), dimensionId)

    return Reactor.findStructure(blockAt)


def assemble(entity):
    pos, dimensionId = tuple(entity.blockPos), entity.dimensionId
    comp = entity.getComponent(CONTROLLER_COMPONENT)
    found = _structureAt(pos, dimensionId) if comp is not None else None
    if found is None:
        return False
    wasAssembled = comp.assembled
    comp.size, comp.facing = found
    comp.assembled = True
    setControllerStates(pos, dimensionId, assembled=True)
    _registerParts(comp, pos, dimensionId)
    if not wasAssembled:
        _notify(pos, dimensionId, "createnuclear.notification.reactor.assembled", "motor_assemble")
    Advancements.awardTier(comp)
    return True


def disassemble(entity):
    pos, dimensionId = tuple(entity.blockPos), entity.dimensionId
    comp = entity.getComponent(CONTROLLER_COMPONENT)
    if comp is None or not comp.assembled or _structureAt(pos, dimensionId) is not None:
        return False
    comp.assembled = False
    setControllerStates(pos, dimensionId, assembled=False, active=False)
    _releaseParts(comp, dimensionId)
    _notify(pos, dimensionId, "createnuclear.notification.reactor.disassembled", "motor_disassemble")
    return True


def _fluidInputComp(dimensionId, pos):
    from .ReactorInputs import fluidInputAt

    entity = fluidInputAt(dimensionId, pos)
    return entity.getComponent(FLUID_INPUT_COMPONENT) if entity is not None else None


def _registerParts(comp, pos, dimensionId):
    found = {Reactor.ROD_INPUT: [], Reactor.FLUID_INPUT: [], Reactor.OUTPUT: [], Reactor.ALARM: []}
    for cell in Reactor.shell(Reactor.bounds(pos, comp.size, comp.facing)):
        name = _blockName(cell, dimensionId)
        if name in found:
            found[name].append(cell)
    from . import ReactorOutputs

    dropped = set(decodePositions(comp.outputs)) - set(found[Reactor.OUTPUT])
    ReactorOutputs.stop(encodePositions(sorted(dropped)), dimensionId)
    comp.rodInputs = encodePositions(found[Reactor.ROD_INPUT])
    comp.fluidInputs = encodePositions(found[Reactor.FLUID_INPUT])
    comp.outputs = encodePositions(found[Reactor.OUTPUT])
    comp.alarms = encodePositions(found[Reactor.ALARM])
    fluidInputs = found[Reactor.FLUID_INPUT]
    total = ReactorInputs.CAPACITY_BY_SIZE.get(comp.size, ReactorInputs.FLUID_CAPACITY_SINGLE)
    for cell, capacity in zip(fluidInputs, ReactorInputs.splitCapacity(total, len(fluidInputs))):
        inputComp = _fluidInputComp(dimensionId, cell)
        if inputComp is not None:
            inputComp.capacity = capacity
            inputComp.controller = "%d,%d,%d" % pos


def _releaseParts(comp, dimensionId):
    from . import ReactorOutputs

    ReactorOutputs.stop(comp.outputs, dimensionId)
    comp.rodInputs = _stillThere(comp.rodInputs, Reactor.ROD_INPUT, dimensionId)
    comp.fluidInputs = _stillThere(comp.fluidInputs, Reactor.FLUID_INPUT, dimensionId)
    comp.outputs = _stillThere(comp.outputs, Reactor.OUTPUT, dimensionId)
    comp.alarms = _stillThere(comp.alarms, Reactor.ALARM, dimensionId)


def _stillThere(positionsText, name, dimensionId):
    return encodePositions([cell for cell in decodePositions(positionsText) if _blockName(cell, dimensionId) == name])


def structureBox(comp, pos):
    return Reactor.bounds(pos, comp.size, comp.facing) if comp.size and comp.facing else None


def controllerForPart(pos, dimensionId):
    pos = tuple(pos)
    for (dim, controllerPos), entity in list(_controllers.items()):
        comp = entity.getComponent(CONTROLLER_COMPONENT) if dim == dimensionId else None
        if comp is not None and (controllerPos == pos or Reactor.inBounds(structureBox(comp, controllerPos), pos)):
            return comp
    return None


def findControllers(pos, dimensionId, placed):
    for (dim, controllerPos), entity in list(_controllers.items()):
        if dim != dimensionId or not Reactor.inScanRange(controllerPos, pos):
            continue
        comp = entity.getComponent(CONTROLLER_COMPONENT)
        if comp is None:
            continue
        inRange = Reactor.inBounds(structureBox(comp, controllerPos), pos)
        if placed and (inRange or not comp.assembled):
            assemble(entity)
        elif not placed and inRange:
            disassemble(entity)


def _assembleAt(pos, dimensionId, attempts=3):
    entity = _controllers.get((dimensionId, pos))
    if entity is not None:
        Advancements.claimOwner(entity.getComponent(CONTROLLER_COMPONENT), dimensionId, pos)
        assemble(entity)
    elif attempts > 0:
        compFactory.CreateGame(levelId).AddTimer(0.05, _assembleAt, pos, dimensionId, attempts - 1)


def updateFramePart(pos, dimensionId):
    if _blockName(pos, dimensionId) != Reactor.FRAME:
        return
    above = _blockName((pos[0], pos[1] + 1, pos[2]), dimensionId) == Reactor.FRAME
    below = _blockName((pos[0], pos[1] - 1, pos[2]), dimensionId) == Reactor.FRAME
    part = Reactor.framePart(above, below)
    blockState = compFactory.CreateBlockState(levelId)
    states = blockState.GetBlockStates(pos, dimensionId) or {}
    if states.get(Reactor.PART) not in (None, part):
        states[Reactor.PART] = part
        blockState.SetBlockStates(pos, states, dimensionId)


def _onPlaced(args):
    name = args.get("fullName")
    if name != Reactor.CONTROLLER and name not in Reactor.PARTS_OF_STRUCTURE and name != REINFORCED_GLASS:
        return
    pos, dimensionId, playerId = (args["x"], args["y"], args["z"]), args.get("dimensionId", 0), args.get("entityId")
    if name == Reactor.CONTROLLER:
        Advancements.notePlacer(dimensionId, pos, playerId)
        _later(_assembleAt, pos, dimensionId)
        return
    if name == Reactor.FRAME:
        ReactorFrames.forgetFrame(pos, dimensionId)
        _later(updateFramePart, pos, dimensionId)
    _later(_afterPartPlaced, pos, dimensionId, name != REINFORCED_GLASS, playerId)


def _afterPartPlaced(pos, dimensionId, structural, playerId):
    if structural:
        findControllers(pos, dimensionId, True)
    if playerId and playerId in (serverApi.GetPlayerList() or ()):
        comp = controllerForPart(pos, dimensionId)
        if comp is not None:
            comp.owner = playerId


def _afterRemoved(pos, dimensionId, name):
    if _blockName(pos, dimensionId) == name:
        return
    findControllers(pos, dimensionId, False)


def _onRemoved(args):
    name = args.get("fullName")
    pos, dimensionId = (args["x"], args["y"], args["z"]), args.get("dimension", args.get("dimensionId", 0))
    if name == Reactor.CONTROLLER:
        _later(_afterControllerRemoved, pos, dimensionId, bool(isGuardedRemoval(pos, dimensionId)))
    elif name in Reactor.PARTS_OF_STRUCTURE:
        _later(_afterRemoved, pos, dimensionId, name)


def _afterControllerRemoved(pos, dimensionId, guarded):
    if _blockName(pos, dimensionId) == Reactor.CONTROLLER:
        return
    ReactorFrames.clear(pos, dimensionId)
    entity = _controllers.get((dimensionId, pos))
    comp = entity.getComponent(CONTROLLER_COMPONENT) if entity is not None else None
    if comp is not None and (comp.pattern or comp.assembled):
        pattern, assembled = comp.pattern, bool(comp.assembled)
        comp.pattern = ""
    else:
        pattern, assembled = _recycled.pop((dimensionId, pos), ("", False))
    if pattern and not guarded:
        from .Drops import dropItemStack

        dropItemStack(ReactorBlueprint.blueprintItem(pattern), dimensionId, pos)
    if assembled:
        ReactorNotify.actionbar(pos, "gold", ["createnuclear.notification.reactor.disassembled"])


def _onControllerUse(args):
    if args.get("blockName") != Reactor.CONTROLLER:
        return
    pos, dimensionId, playerId = (args["x"], args["y"], args["z"]), args.get("dimensionId", 0), args["playerId"]
    entity = _controllers.get((dimensionId, pos))
    comp = entity.getComponent(CONTROLLER_COMPONENT) if entity is not None else None
    if comp is None or not comp.assembled:
        return
    itemComp = compFactory.CreateItem(playerId)
    held = itemComp.GetPlayerItem(_itemPos.CARRIED, 0, True) or {}
    name = held.get("newItemName")
    if name == ReactorBlueprint.BLUEPRINT and not comp.pattern:
        pattern = ReactorBlueprint.patternOf(held.get("userData"))
        if not ReactorBlueprint.hasRods(pattern):
            return
        args["cancel"] = True
        if cooledDown(playerId):
            comp.pattern = pattern
            itemComp.SetInvItemNum(itemComp.GetSelectSlotId(), 0)
            ReactorNotify.playSound(pos, dimensionId, "reactor_activation")
    elif not name and comp.pattern:
        args["cancel"] = True
        if cooledDown(playerId):
            if ReactorHeat.heatLevel(int(comp.heat or 0), int(comp.size or 5)) == ReactorHeat.DANGER:
                comp.owner = playerId
                Advancements.award(playerId, "no_time_to_die")
            item = ReactorBlueprint.blueprintItem(comp.pattern)
            comp.pattern = ""
            itemComp.SetPlayerAllItems({(_itemPos.INVENTORY, itemComp.GetSelectSlotId()): item})
            ReactorNotify.playSound(pos, dimensionId, "reactor_shut_off")


def _onNeighborChanged(args):
    if args.get("blockName") == Reactor.FRAME:
        _later(updateFramePart, (args["posX"], args["posY"], args["posZ"]), args.get("dimensionId", 0))
