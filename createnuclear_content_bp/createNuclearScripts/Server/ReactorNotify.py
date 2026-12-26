# -*- coding: utf-8 -*-

import json

from ..CreateSDK.WorldFx import playWorldSound
from ..QuModLibs.Server import levelId, serverApi
from ..Shared import Settings
from . import WorldSettings

compFactory = serverApi.GetEngineCompFactory()
NOTIFY_RADIUS = 100
COLORS = {"green": u"§a", "white": u"§f", "red": u"§c", "dark_red": u"§4", "gold": u"§6"}
BOLD = u"§l"


def _targets(pos, dimensionId=None):
    if WorldSettings.enabled(Settings.WARN_ALL_PLAYERS):
        return list(serverApi.GetPlayerList() or ())
    low = [value - NOTIFY_RADIUS for value in pos]
    high = [value + 1 + NOTIFY_RADIUS for value in pos]
    found = []
    for playerId in serverApi.GetPlayerList() or ():
        if dimensionId is not None and compFactory.CreateDimension(playerId).GetEntityDimensionId() != dimensionId:
            continue
        foot = compFactory.CreatePos(playerId).GetFootPos()
        if foot and all(lo <= value < hi for lo, value, hi in zip(low, foot, high)):
            found.append(playerId)
    return found


def _sendEach(pos, lines, dimensionId=None):
    command = compFactory.CreateCommand(levelId)
    for playerId in _targets(pos, dimensionId):
        for line in lines:
            command.SetCommand(line, playerId)


def _rawtext(color, parts):
    items = [{"text": COLORS[color] + BOLD}] if color else [{"text": COLORS["white"]}]
    for part in parts:
        items.append({"text": part[1]} if isinstance(part, tuple) else {"translate": part})
    text = json.dumps({"rawtext": items}, ensure_ascii=False)
    return text.encode("utf-8") if not isinstance(text, str) else text


def actionbar(pos, color, parts, dimensionId=None):
    _sendEach(pos, ["/titleraw @s actionbar %s" % _rawtext(color, parts)], dimensionId)


def title(pos, color, titleParts, subtitleParts, times, dimensionId=None):
    _sendEach(pos, ["/title @s times %d %d %d" % tuple(times),
                    "/titleraw @s subtitle %s" % _rawtext(None, subtitleParts),
                    "/titleraw @s title %s" % _rawtext(color, titleParts)], dimensionId)


def playSound(pos, dimensionId, sound):
    playWorldSound("createnuclear." + sound, (pos[0] + 0.5, pos[1] + 0.5, pos[2] + 0.5), dimensionId, 1.0, 1.0)
