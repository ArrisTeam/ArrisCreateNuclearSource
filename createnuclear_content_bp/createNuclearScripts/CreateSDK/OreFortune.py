# -*- coding: utf-8 -*-
from ._binding import ModuleBinding, requireHost

requireHost(__name__)

_b0 = ModuleBinding('Content.Server.InteractionHandlers.OreFortuneHandler')

ORE_DROPS = _b0.bind('ORE_DROPS')
FORTUNE = _b0.bind('FORTUNE')
fortuneLevel = _b0.bind('fortuneLevel')
