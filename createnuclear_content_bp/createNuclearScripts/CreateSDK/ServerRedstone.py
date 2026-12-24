# -*- coding: utf-8 -*-
from ._binding import ModuleBinding, requireHost

requireHost(__name__)

_b0 = ModuleBinding('Content.Server.Redstone.StoredPower')

follow = _b0.bind('follow')
refresh = _b0.bind('refresh')
