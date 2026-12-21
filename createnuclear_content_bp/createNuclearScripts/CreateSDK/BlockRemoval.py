# -*- coding: utf-8 -*-
from ._binding import ModuleBinding, requireHost

requireHost(__name__)

_b0 = ModuleBinding('Content.Server.ModServerSystem')
_b1 = ModuleBinding('Content.Server.ServerWorld')
_b2 = ModuleBinding('Content.Shared.Config')

onBlockRemove = _b0.bind('onBlockRemove')
ServerWorld = _b1.bind('ServerWorld')
CreateBlockInitComponent = _b2.bind('CreateBlockInitComponent')
