# -*- coding: utf-8 -*-
from ._binding import ModuleBinding, requireHost

requireHost(__name__)

_b0 = ModuleBinding('ArrisKit.Server.WorldFx')

playWorldSound = _b0.bind('playWorldSound')
