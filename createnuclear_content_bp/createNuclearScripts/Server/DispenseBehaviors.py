# -*- coding: utf-8 -*-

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


def register(names, handler, nativeResult=None, afterNative=None):
    if not _behaviors:
        listenServerEvent("ContainerItemChangedServerEvent", _onDispenserChanged)
        listenServerEvent("OnSimTickServerEvent", _onDispenseTick)
        listenServerEvent("AddEntityServerEvent", _onItemSpawned)
    _behaviors.append((frozenset(names), handler, nativeResult, afterNative))


def _onDispenserChanged(args):
    if args.get("containerType") != DISPENSER or args.get("pos") is None:
        return
    pos, dimensionId, slot = tuple(args["pos"]), args.get("dimensionId", 0), args.get("slot", 0)
    if _claimNative(pos, dimensionId, slot, (args.get("newItemDict") or {}).get("newItemName")):
        return
    for names, handler, nativeResult, afterNative in _behaviors:
        item = Dispensers.dispensed(args.get("oldItemDict"), args.get("newItemDict"), names)
        if item:
            _pending.append([pos, dimensionId, slot, item, handler, SEARCH_TICKS, nativeResult, afterNative])
            return


def _claimNative(pos, dimensionId, slot, newName):
    for entry in _pending:
        if entry[0] == pos and entry[1] == dimensionId and entry[2] == slot and entry[7] is not None and entry[6] == newName:
            _pending.remove(entry)
            compFactory.CreateGame(levelId).AddTimer(0.05, _afterNative, entry[7], pos, dimensionId, slot, entry[3])
            return True
    return False


def _facing(pos, dimensionId):
    states = compFactory.CreateBlockState(levelId).GetBlockStates(pos, dimensionId) or {}
    return int(states.get("facing_direction", -1))


def _afterNative(afterNative, pos, dimensionId, slot, item):
    facing = _facing(pos, dimensionId)
    if Dispensers.front(pos, facing) is not None:
        afterNative(pos, dimensionId, slot, item, facing)


def _onItemSpawned(args):
    if args.get("engineTypeStr") == "minecraft:item" and args.get("id"):
        _recentItems[args["id"]] = _tick[0]


def _onDispenseTick(_args=None):
    _tick[0] += 1
    if _recentItems:
        for entityId, born in list(_recentItems.items()):
            if _tick[0] - born > RECENT_TICKS:
                del _recentItems[entityId]
    if not _pending:
        return
    for entry in list(_pending):
        entry[5] -= 1
        if _tryDispense(*entry[:5]) or entry[5] <= 0:
            _pending.remove(entry)


def _tryDispense(pos, dimensionId, slot, item, handler):
    facing = _facing(pos, dimensionId)
    front = Dispensers.front(pos, facing)
    if front is None:
        return True
    dropped = _findDropped(front, dimensionId, item)
    if dropped is None:
        return False
    handler(pos, dimensionId, slot, item, facing, dropped)
    return True


def _findDropped(front, dimensionId, item):
    low = tuple(c - 1 for c in front)
    high = tuple(c + 2 for c in front)
    itemComp = compFactory.CreateItem(levelId)
    for entityId in compFactory.CreateGame(levelId).GetEntitiesInSquareArea(None, low, high, dimensionId) or ():
        if entityId not in _recentItems or compFactory.CreateEngineType(entityId).GetEngineTypeStr() != "minecraft:item":
            continue
        if (itemComp.GetDroppedItem(entityId) or {}).get("newItemName") == item:
            return entityId
    return None
