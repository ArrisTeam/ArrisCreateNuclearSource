# -*- coding: utf-8 -*-
from ._binding import ModuleBinding, requireHost

requireHost(__name__)

_b0 = ModuleBinding('Content.Shared.Config.CraftingRemainderConfig')

CRAFTING_REMAINDERS = _b0.bind('CRAFTING_REMAINDERS')
