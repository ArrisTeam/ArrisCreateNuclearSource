# -*- coding: utf-8 -*-
from ._binding import ModuleBinding, requireHost

requireHost(__name__)

_b0 = ModuleBinding('Content.Server.ModServerSystem')
_b1 = ModuleBinding('Content.Shared.Config')

onBlockRemove = _b0.bind('onBlockRemove')
CreateBlockInitComponent = _b1.bind('CreateBlockInitComponent')
