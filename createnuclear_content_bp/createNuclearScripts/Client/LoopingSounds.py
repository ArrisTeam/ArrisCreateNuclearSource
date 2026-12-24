# -*- coding: utf-8 -*-

import math

from ..QuModLibs.Client import clientApi, levelId
from ..Shared import SoundRange
from . import LocalComps

MIN_PLAY_SECONDS = 0.5


def listener():
    return (LocalComps.localPlayer(), LocalComps.playerComp("Pos").GetPos(),
            LocalComps.levelComp("Game").GetCurrentDimension())


class LoopingSounds(object):

    def __init__(self, sound, reach):
        self.sound = sound
        self.reach = reach
        self.playing = {}
        self.stopping = {}

    def _stop(self, key):
        current = self.playing.pop(key)
        self.stopping[current[0]] = current[1]

    def set(self, key, blockPos, wanted, now, heardBy=None):
        current = self.playing.get(key)
        if not wanted or not blockPos:
            if current is not None:
                self._stop(key)
            return
        if (current is not None and current[2] == SoundRange.POSITIONAL) or not heardBy or not heardBy[1]:
            return
        center = (blockPos[0] + 0.5, blockPos[1] + 0.5, blockPos[2] + 0.5)
        distance = math.sqrt(sum((a - b) ** 2 for a, b in zip(heardBy[1], center)))
        band = SoundRange.bandOf(distance, self.reach, current[2] if current is not None else None)
        if current is not None:
            if band == current[2] or now - current[1] < MIN_PLAY_SECONDS:
                return
            self._stop(key)
        if band is None:
            return
        audio = clientApi.GetEngineCompFactory().CreateCustomAudio(levelId)
        if band == SoundRange.POSITIONAL:
            musicId = audio.PlayCustomMusic(self.sound, center, 1.0, 1.0, True, None)
        else:
            musicId = audio.PlayCustomMusic(self.sound, (0.0, 0.0, 0.0), SoundRange.volumeOf(band), 1.0, True, heardBy[0])
        if SoundRange.started(musicId):
            self.playing[key] = (musicId, now, band)

    def flush(self, now):
        audio = None
        for musicId, started in list(self.stopping.items()):
            if now - started >= MIN_PLAY_SECONDS:
                audio = audio or clientApi.GetEngineCompFactory().CreateCustomAudio(levelId)
                audio.StopCustomMusicById(musicId, 0.0)
                del self.stopping[musicId]

    def forget(self):
        self.playing.clear()
        self.stopping.clear()
