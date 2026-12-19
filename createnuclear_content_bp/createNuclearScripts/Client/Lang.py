# -*- coding: utf-8 -*-

from ..QuModLibs.Client import clientApi, levelId


def text(key):
    value = clientApi.GetEngineCompFactory().CreateGame(levelId).GetChinese(key) or key
    if not isinstance(value, str):
        value = value.encode("utf-8")
    return value


def itemName(name):
    info = clientApi.GetEngineCompFactory().CreateItem(levelId).GetItemBasicInfo(name, 0) or {}
    value = info.get("itemName") or name
    if not isinstance(value, str):
        value = value.encode("utf-8")
    return value
