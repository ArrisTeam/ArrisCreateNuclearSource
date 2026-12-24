# -*- coding: utf-8 -*-
from ._binding import ModuleBinding, requireHost

requireHost(__name__)

_b0 = ModuleBinding('Content.Server.Helpers.DeployerOwnPlacements')

registerRule = _b0.bind('registerRule')
