# -*- coding: utf-8 -*-
from ._binding import ModuleBinding, requireHost

requireHost(__name__)

_b0 = ModuleBinding('Content.Shared.CopycatRules')

limitNamespaceMaterials = _b0.bind('limitNamespaceMaterials')
addTranslucentMaterials = _b0.bind('addTranslucentMaterials')
