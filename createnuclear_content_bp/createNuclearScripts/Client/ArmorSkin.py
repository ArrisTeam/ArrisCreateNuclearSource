# -*- coding: utf-8 -*-

from ..QuModLibs.Client import clientApi
from ..Shared import Armor
from .EventListen import listenClientEvent

VANILLA = "controller.render.player.third_person"
VANILLA_CONDITION = "!variable.is_first_person && !variable.map_face_icon && !query.is_spectator"
SUIT = "controller.render.createnuclear.player_suit"
_applied = set()


def register(_ctx):
    listenClientEvent("AddPlayerCreatedClientEvent", _onPlayerCreated)
    listenClientEvent("RemovePlayerAOIClientEvent", _onPlayerLeftView)
    apply(clientApi.GetLocalPlayerId())


def apply(playerId):
    if not playerId or playerId in _applied:
        return False
    render = clientApi.GetEngineCompFactory().CreateActorRender(playerId)
    if not render.RemovePlayerRenderController(VANILLA):
        return False
    render.RemovePlayerRenderController(SUIT)
    _applied.add(playerId)
    wearing = Armor.anyWearingQuery()
    render.AddPlayerRenderController(VANILLA, "%s && !(%s)" % (VANILLA_CONDITION, wearing))
    render.AddPlayerRenderController(SUIT, "%s && (%s)" % (VANILLA_CONDITION, wearing))
    render.RebuildPlayerRender()
    return True


def _onPlayerCreated(args):
    apply(args.get("playerId"))


def _onPlayerLeftView(args):
    _applied.discard(args.get("playerId"))
