# -*- coding: utf-8 -*-

import math

ITEM_SIZE = 0.25
SPREAD = 0.11485000171139836
SPLIT_MIN, SPLIT_MAX = 10, 30


def _triangle(mean, rand):
    return mean + SPREAD * (rand() - rand())


def containerDrops(count, pos, rand, randint):
    span = 1.0 - ITEM_SIZE
    origin = (math.floor(pos[0]) + rand() * span + ITEM_SIZE / 2, math.floor(pos[1]) + rand() * span,
              math.floor(pos[2]) + rand() * span + ITEM_SIZE / 2)
    parts = []
    while count > 0:
        part = min(count, randint(SPLIT_MIN, SPLIT_MAX))
        count -= part
        parts.append((part, origin, (_triangle(0.0, rand), _triangle(0.2, rand), _triangle(0.0, rand))))
    return parts


def resourceDrop(pos, rand):
    at = (pos[0] + 0.5 + rand() * 0.5 - 0.25, pos[1] + 0.5 + rand() * 0.5 - 0.25 - ITEM_SIZE / 2,
          pos[2] + 0.5 + rand() * 0.5 - 0.25)
    return at, (rand() * 0.2 - 0.1, 0.2, rand() * 0.2 - 0.1)
