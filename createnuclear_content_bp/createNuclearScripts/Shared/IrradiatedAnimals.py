# -*- coding: utf-8 -*-

from collections import OrderedDict

CAT = "createnuclear:irradiated_cat"
CHICKEN = "createnuclear:irradiated_chicken"
COW = "createnuclear:irradiated_cow"
WOLF = "createnuclear:irradiated_wolf"
ENTITIES = frozenset((CAT, CHICKEN, COW, WOLF))
YELLOWCAKE = "createnuclear:yellowcake"
TAMING_REFUSERS = frozenset((CAT, WOLF))
TAMING_WIP_KEY = "irradiated.taming.wip"
SPAWN_EGGS = OrderedDict([
    ("wolf_irradiated_spawn_egg", (WOLF, 0x42452B, 0x4C422B)),
    ("cat_irradiated_spawn_egg", (CAT, 0x382C19, 0x742728)),
    ("chicken_irradiated_spawn_egg", (CHICKEN, 0x6B9455, 0x95393C)),
])
