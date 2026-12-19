# -*- coding: utf-8 -*-

import time

from ..QuModLibs.Client import AllowCall, clientApi
from .EventListen import listenClientEvent

EFFECTS = ("radiation", "iodine")
PENDING_SECONDS = 3.0
_emitters = {}
_pending = {}


def register(_ctx):
    listenClientEvent("AddEntityClientEvent", _onTippedArrowAdded)
    listenClientEvent("RemoveEntityClientEvent", _onTippedArrowRemoved)


def _attach(arrowId, effect):
    particles = clientApi.GetEngineCompFactory().CreateParticleSystem(None)
    emitterId = particles.CreateBindEntityNew("createnuclear:tipped_arrow_%s" % effect, arrowId, "", (0, 0, 0), (0, 0, 0))
    if emitterId:
        _emitters[arrowId] = emitterId
    return bool(emitterId)


@AllowCall
def CreateNuclearTippedArrowShot(arrowId, effect):
    if not isinstance(arrowId, (str, type(u""), int)) or effect not in EFFECTS or arrowId in _emitters:
        return
    if not _attach(arrowId, effect):
        now = time.time()
        for stale in [key for key, (_effect, since) in _pending.items() if now - since > PENDING_SECONDS]:
            del _pending[stale]
        _pending[arrowId] = (effect, now)


def _onTippedArrowAdded(args):
    entry = _pending.pop(args.get("id"), None)
    if entry is not None:
        _attach(args.get("id"), entry[0])


def _onTippedArrowRemoved(args):
    arrowId = args.get("id")
    _pending.pop(arrowId, None)
    emitterId = _emitters.pop(arrowId, None)
    if emitterId:
        clientApi.GetEngineCompFactory().CreateParticleSystem(None).Remove(emitterId)
