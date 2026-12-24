# -*- coding: utf-8 -*-

import time

from ..QuModLibs.Client import AllowCall, clientApi, levelId
from ..Shared import Fluids
from .EventListen import listenClientEvent

compFactory = clientApi.GetEngineCompFactory()
_expected = []


def register(_ctx):
    listenClientEvent("ClientItemUseOnEvent", _onLocalBucketUse)
    listenClientEvent("PlaySoundClientEvent", _onBucketSound)


def _near(first, second, radius):
    return sum((a - b) * (a - b) for a, b in zip(first, second)) <= radius * radius


def _expect(pos, replaced, sound):
    now = time.time()
    _expected[:] = [entry for entry in _expected if entry[0] > now and not (
        entry[2] == replaced and entry[3] == sound and _near(entry[1], pos, Fluids.SOUND_SWAP_RANGE))]
    _expected.append([now + Fluids.SOUND_SWAP_SECONDS, pos, replaced, sound])


def _position(value):
    if not isinstance(value, (tuple, list)) or len(value) != 3:
        return None
    if not all(isinstance(axis, (int, float)) and not isinstance(axis, bool) for axis in value):
        return None
    return tuple(float(axis) for axis in value)


@AllowCall
def CreateNuclearBucketSoundSwap(pos, replaced, sound):
    pos = _position(pos)
    if pos is not None and (replaced, sound) in Fluids.SOUND_SWAPS:
        _expect(pos, replaced, sound)


@AllowCall
def CreateNuclearVaporizeSmoke(cell):
    cell = _position(cell)
    if cell is not None:
        compFactory.CreateParticleSystem(None).Create(Fluids.VAPORIZE_PARTICLE, tuple(axis + 0.5 for axis in cell), (0, 0, 0))


def _onLocalBucketUse(args):
    playerId = args.get("entityId")
    if playerId != clientApi.GetLocalPlayerId():
        return
    swap = Fluids.bucketSoundSwap((args.get("itemDict") or {}).get("newItemName"), args.get("blockName"))
    pos = _position(compFactory.CreatePos(playerId).GetFootPos()) if swap is not None else None
    if pos is not None:
        _expect(pos, swap[0], swap[1])


def _onBucketSound(args):
    name = args.get("name")
    if not _expected or name not in (Fluids.ENGINE_EMPTY_SOUND, Fluids.ENGINE_FILL_SOUND):
        return
    pos = _position(args.get("pos"))
    now = time.time()
    _expected[:] = [entry for entry in _expected if entry[0] > now]
    for entry in _expected:
        if pos is not None and entry[2] == name and _near(entry[1], pos, Fluids.SOUND_SWAP_RANGE):
            _expected.remove(entry)
            args["cancel"] = True
            compFactory.CreateCustomAudio(levelId).PlayCustomMusic(entry[3], pos, args.get("volume", 1.0),
                                                                   args.get("pitch", 1.0), False, None)
            return
