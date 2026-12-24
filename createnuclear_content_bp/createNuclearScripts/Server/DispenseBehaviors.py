# -*- coding: utf-8 -*-

from ..CreateSDK.ConsumedDrops import mark as markConsumed
from ..QuModLibs.Server import levelId, serverApi
from ..Shared import Dispensers
from .EventListen import listenServerEvent

compFactory = serverApi.GetEngineCompFactory()
DISPENSER = serverApi.GetMinecraftEnum().ContainerType.DISPENSER
SEARCH_TICKS = 2
RECENT_TICKS = SEARCH_TICKS + 1

_behaviors = []
_pending = []
_recentItems = {}
_tick = [0]


class _Behavior(object):

    def __init__(self, names, handler, nativeResult, afterNative, swallows):
        self.names, self.handler = frozenset(names), handler
        self.nativeResult, self.afterNative, self.swallows = nativeResult, afterNative, swallows


class _Drop(object):

    def __init__(self, dimensionId, pos, item):
        self.born, self.dimensionId, self.pos, self.item = _tick[0], dimensionId, pos, item


class _Shot(object):

    def __init__(self, pos, dimensionId, slot, item, behavior):
        self.pos, self.dimensionId, self.slot, self.item, self.behavior = pos, dimensionId, slot, item, behavior
        self.facing = facingOf(pos, dimensionId)
        self.launch = Dispensers.launchPosition(pos, self.facing) if self.facing in Dispensers.FACING else None
        self.ticks = SEARCH_TICKS
        self.dropped = None

    def fits(self, drop):
        return self.launch is not None and drop.dimensionId == self.dimensionId and drop.item in (None, self.item) \
            and Dispensers.ejected(drop.pos, self.launch)

    def take(self, entityId):
        self.dropped = entityId
        _recentItems.pop(entityId, None)
        if self.behavior.swallows:
            markConsumed(entityId)


def register(names, handler, nativeResult=None, afterNative=None, swallows=False):
    if not _behaviors:
        listenServerEvent("ContainerItemChangedServerEvent", _onDispenserChanged)
        listenServerEvent("OnSimTickServerEvent", _onDispenseTick)
        listenServerEvent("AddEntityServerEvent", _onItemSpawned)
    _behaviors.append(_Behavior(names, handler, nativeResult, afterNative, swallows))


def facingOf(pos, dimensionId):
    states = compFactory.CreateBlockState(levelId).GetBlockStates(pos, dimensionId) or {}
    return int(states.get("facing_direction", -1))


def _onDispenserChanged(args):
    if args.get("containerType") != DISPENSER or args.get("pos") is None:
        return
    pos, dimensionId, slot = tuple(args["pos"]), args.get("dimensionId", 0), args.get("slot", 0)
    if _claimNative(pos, dimensionId, slot, (args.get("newItemDict") or {}).get("newItemName")):
        return
    for behavior in _behaviors:
        item = Dispensers.dispensed(args.get("oldItemDict"), args.get("newItemDict"), behavior.names)
        if item:
            shot = _Shot(pos, dimensionId, slot, item, behavior)
            _pending.append(shot)
            _search(shot)
            return


def _claimNative(pos, dimensionId, slot, newName):
    for shot in _pending:
        behavior = shot.behavior
        if shot.dropped is None and shot.pos == pos and shot.dimensionId == dimensionId and shot.slot == slot \
                and behavior.afterNative is not None and behavior.nativeResult == newName:
            _pending.remove(shot)
            compFactory.CreateGame(levelId).AddTimer(0.05, _afterNative, behavior.afterNative, pos, dimensionId, slot, shot.item)
            return True
    return False


def _afterNative(afterNative, pos, dimensionId, slot, item):
    facing = facingOf(pos, dimensionId)
    if Dispensers.front(pos, facing) is not None:
        afterNative(pos, dimensionId, slot, item, facing)


def _onItemSpawned(args):
    if args.get("engineTypeStr") != "minecraft:item" or not args.get("id"):
        return
    pos = (args.get("posX"), args.get("posY"), args.get("posZ"))
    if None in pos:
        return
    drop = _recentItems[args["id"]] = _Drop(args.get("dimensionId", 0), pos, args.get("itemName"))
    shot = next((shot for shot in _pending if shot.dropped is None and shot.fits(drop)), None)
    if shot is not None:
        shot.take(args["id"])


def _search(shot):
    entityId = next((entityId for entityId, drop in _recentItems.items() if shot.fits(drop)), None)
    if entityId is not None:
        shot.take(entityId)


def _onDispenseTick(_args=None):
    _tick[0] += 1
    if _recentItems:
        for entityId, drop in list(_recentItems.items()):
            if _tick[0] - drop.born > RECENT_TICKS:
                del _recentItems[entityId]
    for shot in list(_pending):
        shot.ticks -= 1
        paired = _paired(shot)
        if not paired and shot.ticks > 0:
            continue
        _pending[:] = [waiting for waiting in _pending if waiting is not shot]
        if paired:
            _dispense(shot)


def _paired(shot):
    return shot.dropped is not None and _itemOf(shot.dropped) == shot.item


def _dispense(shot):
    shot.behavior.handler(shot.pos, shot.dimensionId, shot.slot, shot.item, shot.facing, shot.dropped)
    if not shot.behavior.swallows and _itemOf(shot.dropped) is None:
        markConsumed(shot.dropped)


def _itemOf(entityId):
    return (compFactory.CreateItem(levelId).GetDroppedItem(entityId) or {}).get("newItemName")
