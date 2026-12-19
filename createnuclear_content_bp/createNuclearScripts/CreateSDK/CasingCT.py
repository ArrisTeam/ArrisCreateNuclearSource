# -*- coding: utf-8 -*-
from ._binding import ModuleBinding, requireHost

requireHost(__name__)

_b0 = ModuleBinding('Content.Shared.CasingCT')
_b1 = ModuleBinding('Content.Shared.CasingCTTable')

registerCasing = _b0.bind('registerCasing')
LAYOUT_ID = _b1.bind('LAYOUT_ID')
