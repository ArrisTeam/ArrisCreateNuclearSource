# -*- coding: utf-8 -*-

EXPERIENCE = {
    "createnuclear:lead_ingot": 0.1,
    "createnuclear:nitrogen_concentrate": 0.1,
    "createnuclear:raw_uranium": 0.1,
}
STORED_XP_KEY = "StoredXPInt"
STORED_XP_SCALE = 100


def storedExperience(item):
    return int(round(EXPERIENCE.get(item, 0.0) * STORED_XP_SCALE))
