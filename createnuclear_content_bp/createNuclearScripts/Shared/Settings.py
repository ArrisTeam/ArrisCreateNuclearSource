# -*- coding: utf-8 -*-

try:
    _TEXT_TYPES = (str, unicode)
except NameError:
    _TEXT_TYPES = (str,)

MAX_LINE = 22
LAYOUT_VERSION = 1

NUKE_FLASH = "nuke_flash"
NUKE_SHAKE = "nuke_shake"
NUKE_BREAKS_BLOCKS = "nuke_breaks_blocks"
NUKE_IRRADIATES_LAND = "nuke_irradiates_land"
RADIATION = "radiation"
WARN_ALL_PLAYERS = "warn_all_players"


class Setting(object):
    __slots__ = ("key", "default", "title")

    def __init__(self, key, default, title):
        self.key = key
        self.default = default
        self.title = title


class Group(object):

    def __init__(self, storageKey, header, settings):
        self.storageKey = storageKey
        self.header = header
        self.settings = tuple(settings)
        self.byKey = dict((setting.key, setting) for setting in self.settings)

    def defaults(self):
        return dict((setting.key, setting.default) for setting in self.settings)

    def settingKey(self, key):
        if not isinstance(key, _TEXT_TYPES):
            return None
        try:
            key = str(key)
        except UnicodeError:
            return None
        return key if key in self.byKey else None

    def isValidValue(self, key, value):
        return self.settingKey(key) is not None and isinstance(value, bool)

    def fromStored(self, data):
        values = self.defaults()
        stored = data.get("values") if isinstance(data, dict) else None
        if isinstance(stored, dict):
            for key, value in stored.items():
                if self.isValidValue(key, value):
                    values[self.settingKey(key)] = value
        return values

    def toStored(self, values):
        return {"v": LAYOUT_VERSION,
                "values": dict((key, value) for key, value in values.items()
                               if key in self.byKey and value != self.byKey[key].default)}


LOCAL = Group("createnuclear_local_settings", "【本机设置】", (
    Setting(NUKE_FLASH, True, "核爆的白色闪光"),
    Setting(NUKE_SHAKE, True, "核爆的镜头抖动"),
))
WORLD = Group("createnuclear:world_settings", "【世界设置（房主或管理员能改）】", (
    Setting(NUKE_BREAKS_BLOCKS, True, "核爆破坏方块"),
    Setting(NUKE_IRRADIATES_LAND, True, "核爆生成辐射群系"),
    Setting(RADIATION, True, "辐射：物品、辐射群系与传染"),
    Setting(WARN_ALL_PLAYERS, False, "反应堆的提示发给所有玩家"),
))


def payload(values, canEdit):
    return {"values": dict((setting.key, bool(values.get(setting.key, setting.default))) for setting in WORLD.settings),
            "edit": bool(canEdit)}


def isValidPayload(data):
    if not isinstance(data, dict) or not isinstance(data.get("edit"), bool):
        return False
    values = data.get("values")
    if not isinstance(values, dict) or len(values) != len(WORLD.settings):
        return False
    return all(WORLD.isValidValue(key, value) for key, value in values.items())
