# -*- coding: utf-8 -*-

from ..CreateSDK.ChunkParking import isParked
from ..CreateSDK.Ecs import System, registerSystem
from ..CreateSDK.Log import diagnostic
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
IMMOVABLE = frozenset((Reactor.CASING, Reactor.CORE, Reactor.FRAME))
SETTLE_TICKS = 4
POLL_TICKS = 20
REACH = 8
PART_FIELDS = (("rodInputs", Reactor.ROD_INPUT), ("fluidInputs", Reactor.FLUID_INPUT), ("outputs", Reactor.OUTPUT),
               ("alarms", Reactor.ALARM))
_controllers = {}
_recycled = {}
_placed, _removed = {}, {}
_frames = set()
_due = {}
_misfits = {}
_unsettled = set()
_tick = [0]


def register(ctx):
    ctx.ext.registerBlock(Reactor.CONTROLLER, components=CONTROLLER_COMPONENTS, behaviours=CONTROLLER_BEHAVIOURS)

    @registerSystem("ServerWorld", priority=400)
    class CreateNuclearReactorSystem(System):

        requiredComponents = [CONTROLLER_COMPONENT]

        def onEntityAdded(self, entity):
            super(CreateNuclearReactorSystem, self).onEntityAdded(entity)
            key = (entity.dimensionId, tuple(entity.blockPos))
            _controllers[key] = entity
            _due[key] = SETTLE_TICKS

        def onEntityRemoved(self, entity):
            _stashRecycled(entity)
            _forget(entity)
            _recheckNeighbors(entity.dimensionId, tuple(entity.blockPos))
            super(CreateNuclearReactorSystem, self).onEntityRemoved(entity)

        def onEntitySilentRemoved(self, entity):
            _forget(entity)
            super(CreateNuclearReactorSystem, self).onEntitySilentRemoved(entity)

        def update(self, dt=0):
            _tick[0] += 1
            _updateStructures(_tick[0])

    listenServerEvent("EntityPlaceBlockAfterServerEvent", _onPlaced)
    listenServerEvent("BlockRemoveServerEvent", _onRemoved)
    listenServerEvent("BlockNeighborChangedServerEvent", _onNeighborChanged)
    listenServerEvent("ServerBlockUseEvent", _onControllerUse)
    listenServerEvent("PistonActionServerEvent", _onPiston)
    if ctx.hasCapability("deployer_block_use"):
        result = ctx.ext.deployers.registerBlockUse(Reactor.CONTROLLER, _onDeployerUse)
        if not (result or {}).get("ok"):
            diagnostic("reactor controller deployer use not registered: %s" % (result or {}).get("error"))


def controllers():
    return _controllers


def transferring(dimensionId, pos):
    # During a sliced capture or landing there must only be one material owner.
    system = serverApi.GetSystem("ValkyrienBE", "ValkyrienBEServerSystem")
    check = getattr(system, "IsSnapshotWorldCellBusy", None)
    return bool(check and check(dimensionId, pos))


def _forget(entity):
    key = (entity.dimensionId, tuple(entity.blockPos))
    if _controllers.get(key) is entity:
        del _controllers[key]
        _due.pop(key, None)
        _misfits.pop(key, None)
        _unsettled.discard(key)


def _recheckNeighbors(dimensionId, pos):
    for key in _controllers:
        if key[0] == dimensionId and all(abs(key[1][axis] - pos[axis]) <= 2 * REACH for axis in range(3)):
            _due.setdefault(key, 0)


def _remainsOf(comp):
    if comp is None or not (comp.pattern or comp.assembled or comp.alarms or comp.outputs):
        return None
    return _blueprintOf(comp), bool(comp.assembled), comp.alarms, comp.outputs


def _stashRecycled(entity):
    remains = _remainsOf(entity.getComponent(CONTROLLER_COMPONENT))
    if remains is None:
        return
    key = (entity.dimensionId, tuple(entity.blockPos))
    _recycled[key] = remains
    compFactory.CreateGame(levelId).AddTimer(RECYCLED_SECONDS, _recycled.pop, key, None)


def _later(fn, *args):
    compFactory.CreateGame(levelId).AddTimer(0.0, fn, *args)


def _blockName(pos, dimensionId):
    return (compFactory.CreateBlockInfo(levelId).GetBlockNew(pos, dimensionId) or {}).get("name")


def chunkLoaded(pos, dimensionId):
    return bool(compFactory.CreateChunkSource(levelId).CheckChunkState(dimensionId, tuple(pos)))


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


class _BlockNames(object):

    def __init__(self, dimensionId):
        self.dimensionId = dimensionId
        self.names = {}

    def at(self, pos):
        name = self.names.get(pos)
        if name is None:
            name = self.names[pos] = _blockName(pos, self.dimensionId) or ""
        return name


def _structureAt(pos, dimensionId, blocks):
    return Reactor.findStructure(lambda rel: blocks.at((pos[0] + rel[0], pos[1] + rel[1], pos[2] + rel[2])),
                                 _misfits.setdefault((dimensionId, pos), {}))


def _corners(pos):
    return [(pos[0] + dx, pos[1], pos[2] + dz) for dx in (-REACH, REACH) for dz in (-REACH, REACH)]


def _surroundingsLoaded(pos, dimensionId):
    return all(chunkLoaded(corner, dimensionId) for corner in _corners(pos))


def _updateStructures(gameTick):
    placers = _takeChanges() if _placed or _removed or _frames else ()
    for key, entity in list(_controllers.items()):
        comp = entity.getComponent(CONTROLLER_COMPONENT)
        if comp is not None:
            _updateStructure(key, comp, (gameTick + sum(key[1])) % POLL_TICKS == 0)
    for (dimensionId, pos), playerId in placers:
        comp = controllerForPart(pos, dimensionId)
        if comp is not None:
            comp.owner = playerId


def _takeChanges():
    placed, removed, frames = dict(_placed), dict(_removed), set(_frames)
    for table in (_placed, _removed, _frames):
        table.clear()
    for dimensionId, pos in frames:
        updateFramePart(pos, dimensionId)
    cells = [key for key, name in removed.items() if _blockName(key[1], key[0]) != name]
    cells += [key for key in placed if _blockName(key[1], key[0]) in Reactor.PARTS_OF_STRUCTURE]
    for key, entity in _controllers.items():
        comp = entity.getComponent(CONTROLLER_COMPONENT)
        if key in placed:
            _due[key] = 0
        elif comp is not None and _touched(comp, key, cells):
            _due.setdefault(key, 0)
    online = serverApi.GetPlayerList() or ()
    return [(key, playerId) for key, playerId in placed.items() if playerId in online]


def _touched(comp, key, cells):
    box = structureBox(comp, key[1])
    return any(dimensionId == key[0] and Reactor.inScanRange(key[1], pos) and (not comp.assembled or Reactor.inBounds(box, pos))
               for dimensionId, pos in cells)


def _updateStructure(key, comp, onBeat):
    dimensionId, pos = key
    if transferring(dimensionId, pos):
        _due[key] = SETTLE_TICKS
        return
    if _moved(comp, pos):
        _voidParts(comp)
        _due.setdefault(key, 0)
    wait = _due.get(key)
    if wait is None:
        if onBeat and not comp.assembled:
            recognize(comp, pos, dimensionId, polled=True)
        if onBeat and key in _unsettled:
            _settleInputs(comp, pos, dimensionId)
    elif wait > 0:
        _due[key] = wait - 1
    else:
        del _due[key]
        if not recognize(comp, pos, dimensionId):
            _due[key] = POLL_TICKS


def recognize(comp, pos, dimensionId, polled=False):
    Advancements.claimOwner(comp, dimensionId, pos)
    blocks = _BlockNames(dimensionId)
    found = _structureAt(pos, dimensionId, blocks)
    if found is not None:
        assemble(comp, pos, dimensionId, found, blocks)
    elif polled:
        return True
    elif not _surroundingsLoaded(pos, dimensionId):
        return False
    else:
        disassemble(comp, pos, dimensionId)
    _settleInputs(comp, pos, dimensionId)
    return True


def assemble(comp, pos, dimensionId, found, blocks):
    wasAssembled = comp.assembled
    comp.size, comp.facing = found
    comp.assembled = True
    # A moving reactor can be started or stopped without changing its baked
    # palette. Reconcile both bits when terrain takes ownership again.
    setControllerStates(pos, dimensionId, assembled=True, active=bool(comp.active))
    _registerParts(comp, pos, dimensionId, blocks)
    if not wasAssembled:
        _notify(pos, dimensionId, "createnuclear.notification.reactor.assembled", "motor_assemble")
    Advancements.awardTier(comp)


def disassemble(comp, pos, dimensionId):
    wasAssembled = comp.assembled
    comp.assembled = False
    setControllerStates(pos, dimensionId, assembled=False, active=False)
    _releaseParts(comp, pos, dimensionId)
    if wasAssembled:
        _notify(pos, dimensionId, "createnuclear.notification.reactor.disassembled", "motor_disassemble")


def _fluidInputComp(dimensionId, pos):
    from .ReactorInputs import fluidInputAt

    entity = fluidInputAt(dimensionId, pos)
    return entity.getComponent(FLUID_INPUT_COMPONENT) if entity is not None else None


def _registerParts(comp, pos, dimensionId, blocks):
    from . import ReactorAlarms, ReactorOutputs

    found = dict((name, []) for _field, name in PART_FIELDS)
    for cell in Reactor.shell(Reactor.bounds(pos, comp.size, comp.facing)):
        name = blocks.at(cell)
        if name in found:
            found[name].append(cell)
    ReactorOutputs.stop(_without(comp.outputs, found[Reactor.OUTPUT]), dimensionId)
    ReactorAlarms.recheck(_without(comp.alarms, found[Reactor.ALARM]), dimensionId)
    for field, name in PART_FIELDS:
        setattr(comp, field, encodePositions(found[name]))
    comp.registeredAt = encodePositions((pos,))


def _without(positionsText, cells):
    return encodePositions([cell for cell in decodePositions(positionsText) if cell not in cells])


def _releaseParts(comp, pos, dimensionId):
    from . import ReactorOutputs

    ReactorOutputs.stop(comp.outputs, dimensionId)
    box = structureBox(comp, pos)
    for field, name in PART_FIELDS:
        setattr(comp, field, encodePositions([cell for cell in decodePositions(getattr(comp, field))
                                              if Reactor.inBounds(box, cell) and _blockName(cell, dimensionId) == name]))
    comp.registeredAt = encodePositions((pos,))


def _voidParts(comp):
    for field, _name in PART_FIELDS:
        setattr(comp, field, "")
    comp.registeredAt = ""


def _settleInputs(comp, pos, dimensionId):
    cells = decodePositions(comp.fluidInputs)
    tanks = [_fluidInputComp(dimensionId, cell) for cell in cells]
    if comp.assembled:
        total = ReactorInputs.CAPACITY_BY_SIZE.get(comp.size, ReactorInputs.FLUID_CAPACITY_SINGLE)
        for cell, tank, capacity in zip(cells, tanks, ReactorInputs.splitCapacity(total, len(cells))):
            if tank is not None and not _heldByAnother(tank, cell, pos, dimensionId):
                tank.capacity, tank.controller = capacity, encodePositions((pos,))
    if any(tank is None for tank in tanks):
        _unsettled.add((dimensionId, pos))
        return
    _unsettled.discard((dimensionId, pos))
    if comp.fluidLock and not any(int(tank.amount or 0) > 0 for tank in tanks):
        comp.fluidLock = ""


def _heldByAnother(tank, cell, pos, dimensionId):
    for holder in decodePositions(tank.controller):
        entity = _controllers.get((dimensionId, holder))
        comp = entity.getComponent(CONTROLLER_COMPONENT) if entity is not None else None
        if comp is not None and (holder[1], holder[0], holder[2]) < (pos[1], pos[0], pos[2]):
            return Reactor.inBounds(structureBox(comp, holder), cell)
    return False


def _moved(comp, pos):
    return comp.registeredAt not in ("", encodePositions((pos,)))


def _managers(pos, dimensionId):
    managers = []
    for (dim, controllerPos), entity in _controllers.items():
        if dim == dimensionId and Reactor.inScanRange(controllerPos, pos):
            comp = entity.getComponent(CONTROLLER_COMPONENT)
            if comp is not None and pos in decodePositions(comp.outputs) and not _moved(comp, controllerPos):
                managers.append(controllerPos)
    return managers


def outputClaimed(pos, dimensionId):
    if _managers(pos, dimensionId):
        return True
    if any(dim == dimensionId and Reactor.inScanRange(controllerPos, pos) for dim, controllerPos in _due):
        return None
    if not _surroundingsLoaded(pos, dimensionId) or any(isParked(corner, dimensionId) for corner in _corners(pos)):
        return None
    for offset in Reactor.controllerOffsets():
        cell = (pos[0] + offset[0], pos[1] + offset[1], pos[2] + offset[2])
        if (dimensionId, cell) not in _controllers and _blockName(cell, dimensionId) == Reactor.CONTROLLER:
            return None
    return False


def structureBox(comp, pos):
    return Reactor.bounds(pos, comp.size, comp.facing) if comp.size and comp.facing else None


def controllerForPart(pos, dimensionId):
    pos = tuple(pos)
    for (dim, controllerPos), entity in list(_controllers.items()):
        comp = entity.getComponent(CONTROLLER_COMPONENT) if dim == dimensionId else None
        if comp is not None and (controllerPos == pos or Reactor.inBounds(structureBox(comp, controllerPos), pos)):
            return comp
    return None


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
    if name == Reactor.FRAME:
        _frames.add((dimensionId, pos))
    partPlaced(pos, dimensionId, playerId)


def partPlaced(pos, dimensionId, playerId=None):
    key = (dimensionId, tuple(pos))
    _placed[key] = playerId or _placed.get(key)


def _onRemoved(args):
    name = args.get("fullName")
    pos, dimensionId = (args["x"], args["y"], args["z"]), args.get("dimension", args.get("dimensionId", 0))
    if name == Reactor.CONTROLLER:
        _later(_afterControllerRemoved, pos, dimensionId, bool(isGuardedRemoval(pos, dimensionId)))
    elif name in Reactor.PARTS_OF_STRUCTURE:
        _removed.setdefault((dimensionId, pos), name)


def _afterControllerRemoved(pos, dimensionId, guarded):
    if _blockName(pos, dimensionId) == Reactor.CONTROLLER:
        return
    ReactorFrames.clear(pos, dimensionId)
    entity = _controllers.get((dimensionId, pos))
    comp = entity.getComponent(CONTROLLER_COMPONENT) if entity is not None else None
    remains = _remainsOf(comp)
    if remains is not None:
        comp.pattern = comp.blueprintData = ""
    else:
        remains = _recycled.pop((dimensionId, pos), None) or (None, False, "", "")
    blueprint, assembled, alarms, outputs = remains
    if blueprint and not guarded:
        from .Drops import dropItemStack

        dropItemStack(blueprint, dimensionId, pos)
    if assembled and not guarded:
        ReactorNotify.actionbar(pos, "gold", ["createnuclear.notification.reactor.disassembled"])
    from . import ReactorAlarms, ReactorOutputs

    ReactorAlarms.recheck(alarms, dimensionId)
    for cell in decodePositions(outputs):
        if not any(manager != pos for manager in _managers(cell, dimensionId)):
            ReactorOutputs.setSpeed(dimensionId, cell, 0)


def _blueprintOf(comp):
    return ReactorBlueprint.blueprintItem(comp.pattern, comp.blueprintData) if comp.pattern else None


def _fits(comp, held):
    return not comp.pattern and held.get("newItemName") == ReactorBlueprint.BLUEPRINT \
        and ReactorBlueprint.hasRods(ReactorBlueprint.patternOf(held.get("userData")))


def _insertBlueprint(comp, held, pos, dimensionId):
    comp.pattern = ReactorBlueprint.patternOf(held.get("userData"))
    comp.blueprintData = ReactorBlueprint.itemData(held)
    ReactorNotify.playSound(pos, dimensionId, "reactor_activation")


def _takeBlueprint(comp, pos, dimensionId, playerId):
    if playerId and ReactorHeat.heatLevel(int(comp.heat or 0), int(comp.size or 5)) == ReactorHeat.DANGER:
        comp.owner = playerId
        Advancements.award(playerId, "no_time_to_die")
    item = _blueprintOf(comp)
    comp.pattern = comp.blueprintData = ""
    ReactorNotify.playSound(pos, dimensionId, "reactor_shut_off")
    return item


def _onControllerUse(args):
    if args.get("blockName") != Reactor.CONTROLLER:
        return
    pos, dimensionId, playerId = (args["x"], args["y"], args["z"]), args.get("dimensionId", 0), args["playerId"]
    if transferring(dimensionId, pos):
        args["cancel"] = True
        return
    entity = _controllers.get((dimensionId, pos))
    comp = entity.getComponent(CONTROLLER_COMPONENT) if entity is not None else None
    if comp is None or not comp.assembled:
        return
    itemComp = compFactory.CreateItem(playerId)
    held = itemComp.GetPlayerItem(_itemPos.CARRIED, 0, True) or {}
    if _fits(comp, held):
        args["cancel"] = True
        if cooledDown(playerId):
            _insertBlueprint(comp, held, pos, dimensionId)
            itemComp.SetInvItemNum(itemComp.GetSelectSlotId(), 0)
    elif not held.get("newItemName") and comp.pattern:
        args["cancel"] = True
        if cooledDown(playerId):
            item = _takeBlueprint(comp, pos, dimensionId, playerId)
            itemComp.SetPlayerAllItems({(_itemPos.INVENTORY, itemComp.GetSelectSlotId()): item})


def _onDeployerUse(ctx):
    pos, dimensionId = tuple(ctx.pos), ctx.dimensionId
    if transferring(dimensionId, pos):
        return True
    entity = _controllers.get((dimensionId, pos))
    comp = entity.getComponent(CONTROLLER_COMPONENT) if entity is not None else None
    if comp is None:
        return True
    held = ctx.held() or {}
    if comp.assembled and _fits(comp, held):
        _insertBlueprint(comp, held, pos, dimensionId)
        ctx.take(1)
    elif comp.assembled and comp.pattern:
        if held:
            return False
        item = _takeBlueprint(comp, pos, dimensionId, ctx.owner)
        if not ctx.give(item):
            from .Drops import dropItemStack

            dropItemStack(item, dimensionId, pos)
    return True


def _onNeighborChanged(args):
    dimensionId = args.get("dimensionId", 0)
    if args.get("blockName") == Reactor.FRAME:
        _frames.add((dimensionId, (args["posX"], args["posY"], args["posZ"])))
    name = args.get("toBlockName")
    if name not in Reactor.PARTS_OF_STRUCTURE or name == args.get("fromBlockName"):
        return
    pos = (args["neighborPosX"], args["neighborPosY"], args["neighborPosZ"])
    if name == Reactor.FRAME:
        _frames.add((dimensionId, pos))
    partPlaced(pos, dimensionId)


def _onPiston(args):
    for pos in args.get("blockList") or ():
        if _blockName(tuple(pos), args.get("dimensionId", 0)) in IMMOVABLE:
            args["cancel"] = True
            return
