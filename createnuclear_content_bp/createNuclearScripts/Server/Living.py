# -*- coding: utf-8 -*-

from ..QuModLibs.Server import levelId, serverApi

compFactory = serverApi.GetEngineCompFactory()
_enum = serverApi.GetMinecraftEnum()
_MOB = _enum.EntityType.Mob
_VANILLA = "minecraft:"
_PLAYER = "minecraft:player"
_INANIMATE = "inanimate"
PACKAGE = "create:package"
_POTION_PROOF = frozenset(("minecraft:armor_stand", PACKAGE))
_REMEMBERED = 4096


class _Memory(object):

    def __init__(self):
        self.recent, self.older = {}, {}

    def get(self, entityId):
        known = self.recent.get(entityId)
        if known is None:
            known = self.older.get(entityId)
            if known is not None:
                self.put(entityId, known)
        return known

    def put(self, entityId, living):
        if len(self.recent) >= _REMEMBERED:
            self.recent, self.older = {}, self.recent
        self.recent[entityId] = living


_memory = _Memory()


def _read(entityId):
    engineType = compFactory.CreateEngineType(entityId)
    name = engineType.GetEngineTypeStr()
    flags = engineType.GetEngineType()
    if not name or flags is None or flags < 0:
        return None
    if not flags & _MOB:
        return False
    if name.startswith(_VANILLA) or name == PACKAGE:
        return True
    family = compFactory.CreateAttr(entityId).GetTypeFamily()
    return _INANIMATE not in family if family else None


def isLiving(entityId):
    if not entityId:
        return False
    living = _memory.get(entityId)
    if living is None:
        living = _read(entityId)
        if living is None:
            return False
        _memory.put(entityId, living)
    return living


def takesPotions(entityId):
    if not isLiving(entityId):
        return False
    name = compFactory.CreateEngineType(entityId).GetEngineTypeStr()
    if name in _POTION_PROOF:
        return False
    if name == _PLAYER and compFactory.CreateGame(levelId).GetPlayerGameType(entityId) == _enum.GameType.Spectator:
        return False
    health = compFactory.CreateAttr(entityId).GetAttrValue(_enum.AttrType.HEALTH)
    return health is None or health > 0
