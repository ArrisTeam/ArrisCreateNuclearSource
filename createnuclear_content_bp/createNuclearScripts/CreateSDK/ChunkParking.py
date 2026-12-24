# -*- coding: utf-8 -*-
from ._binding import ModuleBinding, requireHost

requireHost(__name__)

_b0 = ModuleBinding('Content.Server.Helpers.ChunkParkingHooks')

afterNativeWrite = _b0.bind('afterNativeWrite')
isParked = _b0.bind('isParked')
