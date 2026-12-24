# -*- coding: utf-8 -*-

FIRE = "createnuclear:enriching_fire"
CAMPFIRE = "createnuclear:enriching_campfire"
LIT = "createnuclear:lit"
DIRECTIONS = ("south", "west", "north", "east")
CAMPFIRE_LIT_AUX = frozenset((0, 1, 2, 3))
FIRE_SMOKE = "createnuclear:enriching_fire_smoke"
PLAYER_FIRE_COUNT = 20
FIRE_GAP = 2


class FireExposure(object):

    def __init__(self):
        self.entries = {}

    def burns(self, playerId, tick):
        count, last = self.entries.get(playerId, (0, tick))
        count = count + 1 if tick - last <= FIRE_GAP else 1
        self.entries[playerId] = (count, tick)
        return count >= PLAYER_FIRE_COUNT

    def prune(self, tick):
        for playerId, (_count, last) in list(self.entries.items()):
            if tick - last > FIRE_GAP:
                del self.entries[playerId]
