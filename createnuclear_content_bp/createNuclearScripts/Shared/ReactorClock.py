# -*- coding: utf-8 -*-
"""Portable part of a reactor tick. No world, position or ECS references."""
from . import ReactorHeat


class Clock(object):

    def __init__(self, cycle, heat, thermal=""):
        self.overheat = ReactorHeat.OverheatController()
        self.meltdown = ReactorHeat.MeltdownMonitor()
        self.cycle = ReactorHeat.ConsumptionCycle.decode(cycle)
        self.fluidBuffer = 0.0
        self.lastRunHeat = int(heat or 0)
        self.lastAppliedHeat = 0
        if thermal:
            self._load(thermal)

    def _load(self, text):
        try:
            timer, limiter, extra, countdown, fraction, last, output = text.split(",")
            timer, limiter, extra = int(timer), int(limiter), float(extra)
            countdown, fraction, last, output = int(countdown), float(fraction), int(last), int(output)
        except (TypeError, ValueError):
            return
        self.overheat.timer, self.overheat.limiter, self.overheat.overHeat = timer, limiter, extra
        self.meltdown.countdown = countdown
        self.fluidBuffer, self.lastRunHeat, self.lastAppliedHeat = fraction, last, output

    def encode(self):
        return "%d,%d,%.17g,%d,%.17g,%d,%d" % (
            self.overheat.timer, self.overheat.limiter, self.overheat.overHeat,
            self.meltdown.countdown, self.fluidBuffer, self.lastRunHeat, self.lastAppliedHeat)

    def advance(self, pattern, assembled, size, available, inputs, fluid, amount, outputs, tick):
        """Return heat, active, fluid debit, spent rods and output heat (None holds the shaft)."""
        running = ReactorHeat.canRun(pattern, available, inputs, assembled)
        if not running and not (pattern and assembled and ReactorHeat.allAvailable(pattern, available)):
            return 0, False, 0, (), 0
        coolant = ReactorHeat.fluidType(fluid)
        self.overheat.update(ReactorHeat.heatBalance(pattern, available), self.lastRunHeat, amount, coolant)
        heat = ReactorHeat.computeHeat(pattern, available, self.overheat.overHeat)
        if not running:
            return heat, False, 0, (), 0
        self.lastRunHeat = heat
        debit = 0
        if coolant is not None and amount > 1:
            self.fluidBuffer += ReactorHeat.fluidPerTick(coolant, size)
            if self.fluidBuffer >= 1.0:
                debit = int(self.fluidBuffer)
                self.fluidBuffer -= debit
        consumed = self.cycle.update(pattern, tick % ReactorHeat.CHECK_PATTERN_PERIOD == 0)
        output = None
        if outputs and not ReactorHeat.isDanger(heat, size):
            if abs(heat - self.lastAppliedHeat) >= ReactorHeat.RPM_DIVIDER // 2:
                self.lastAppliedHeat = heat
            output = self.lastAppliedHeat
        return heat, True, debit, consumed, output
