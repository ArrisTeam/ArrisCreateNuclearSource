# -*- coding: utf-8 -*-

from ..Shared import Reactor, ReactorDisplaySources as Texts
from ..Shared.ReactorInputs import ROD_ITEMS
from . import Reactor as ServerReactor
from .ReactorRuntime import readInputs

SOURCES = ("heat", "liquid_level", "fuel", "cooler", "reactor_size", "reactor_summary")
LECTERN_TARGET = "create:lectern"
MONOSPACE, WIDE_MONOSPACE = 7.0, 9.0


class _BodyReading(object):
    def __init__(self, reading):
        self.assembled, self.size = reading["assembled"], reading["size"]
        self.active, self.heat, self.pattern = reading["active"], reading["heat"], reading["pattern"]
        self.inputs = reading["available"], reading["fluid"], reading["amount"]


def _controller(ctx):
    if hasattr(ctx, "host"):
        read = getattr(ctx.host, "GetBodyReactorReading", None)
        reference = getattr(ctx, "reference", None)
        sample = read(reference(ctx.sourcePos())) if read and reference else None
        return _BodyReading(sample) if sample else None
    return ServerReactor.controllerForPart(ctx.sourcePos(), ctx.dimensionId)


def _inputs(comp, dimensionId):
    return comp.inputs if isinstance(comp, _BodyReading) else readInputs(comp, dimensionId)[:3]


def _rodCounts(available):
    fuel = sum(count for item, count in available.items() if ROD_ITEMS.get(item) == "fuel")
    cooler = sum(count for item, count in available.items() if ROD_ITEMS.get(item) == "cooler")
    return fuel, cooler


def _heat(comp):
    return int(comp.heat or 0) if comp.pattern else 0


def _summaryRows(comp, dimensionId, mode, width):
    available, _fluidName, fluid = _inputs(comp, dimensionId)
    fuel, cooler = _rodCounts(available)
    return Texts.summaryRows(bool(comp.active), int(comp.size or 5), fuel, cooler, fluid, _heat(comp), mode, width)


def _sources(display):
    def modeField(modes):
        return display.selectField(0, 100, "display_mode", [Texts.text("display_source.reactor.mode." + mode)
                                                             for mode in modes])

    class ReactorStat(display.NumericSingleLineDisplaySource):
        supportsBodyDisplay = True
        NAME = LABEL = ""
        UNIT = None

        def getName(self):
            return Texts.text(self.NAME)

        def allowsLabeling(self, ctx):
            return True

        def configFields(self, ctx, isFirstLine):
            return [display.labelField()] if isFirstLine else [modeField(Texts.STAT_MODES)]

        def provideLine(self, ctx, stats):
            comp = _controller(ctx)
            if comp is None:
                return self.ZERO
            value, maximum = self.read(comp, ctx.dimensionId)
            return Texts.statLine(self.LABEL, value, maximum, ctx.configInt("display_mode"), self.UNIT)

    class Heat(ReactorStat):
        ID, NAME, LABEL = "createnuclear:heat", "display_source.heat", "display_source.reactor.heat"

        def read(self, comp, dimensionId):
            return _heat(comp), Texts.maxHeat(int(comp.size or 5))

    class LiquidLevel(ReactorStat):
        ID, NAME, LABEL = "createnuclear:liquid_level", "display_source.liquid_level", "display_source.reactor.fluid"
        UNIT = Texts.text("generic.unit.fluid.value")

        def read(self, comp, dimensionId):
            return _inputs(comp, dimensionId)[2], Texts.fluidCapacity(int(comp.size or 5))

    class Fuel(ReactorStat):
        ID, NAME, LABEL = "createnuclear:fuel", "display_source.fuel", "display_source.reactor.fuel"

        def read(self, comp, dimensionId):
            return _rodCounts(_inputs(comp, dimensionId)[0])[0], Texts.MAX_FUEL

    class Cooler(ReactorStat):
        ID, NAME, LABEL = "createnuclear:cooler", "display_source.cooler", "display_source.reactor.cooler"

        def read(self, comp, dimensionId):
            return _rodCounts(_inputs(comp, dimensionId)[0])[1], Texts.MAX_COOLER

    class ReactorSize(ReactorStat):
        ID, NAME = "createnuclear:reactor_size", "display_source.size"

        def provideLine(self, ctx, stats):
            comp = _controller(ctx)
            if comp is None:
                return self.ZERO
            return Texts.sizeLine(int(comp.size or 5), ctx.configInt("display_mode"))

    class ReactorSummary(display.DisplaySource):
        supportsBodyDisplay = True
        ID = "createnuclear:reactor_summary"

        def getName(self):
            return Texts.text("display_source.reactor_summary")

        def configFields(self, ctx, isFirstLine):
            return [] if isFirstLine else [modeField(Texts.SUMMARY_MODES)]

        def provideText(self, ctx, stats):
            comp = _controller(ctx)
            if comp is None or not comp.assembled:
                return Texts.notEnabledLines()
            if stats.maxRows < 6:
                return Texts.notEnoughSpaceLines(stats.maxRows)
            width = 10 if stats.maxColumns >= Texts.WIDE_TARGET_COLUMNS else Texts.STAT_GAUGE_WIDTH
            lines = [label + value for label, value in _summaryRows(comp, ctx.dimensionId, ctx.configInt("display_mode"),
                                                                     width)]
            return [u"\n".join(lines)] if ctx.targetId() == LECTERN_TARGET else lines

        def provideFlapDisplayText(self, ctx, stats):
            comp = _controller(ctx)
            if comp is None or not comp.assembled or stats.maxRows < 6:
                ctx.flapDisplayContext = False
                lines = Texts.notEnabledLines() if comp is None or not comp.assembled else Texts.notEnoughSpaceLines(2)
                return [[line] for line in lines]
            rows = _summaryRows(comp, ctx.dimensionId, ctx.configInt("display_mode"), Texts.STAT_GAUGE_WIDTH)
            if stats.maxColumns * MONOSPACE < 6 * MONOSPACE + len(rows[2][1]) * WIDE_MONOSPACE:
                ctx.flapDisplayContext = False
                return [[line] for line in Texts.notEnoughSpaceLines(2)]
            return [[label, value] for label, value in rows]

        def loadFlapDisplayLayout(self, ctx, board, layout, lineIndex):
            if ctx.flapDisplayContext is False:
                if not layout.isLayout("Default"):
                    layout.loadDefault(board.getMaxCharCount())
                return
            isText = lineIndex in (0, 1)
            key = "ReactorText" if isText else "ReactorGauge"
            if layout.isLayout(key):
                return
            labelLength = int(Texts.labelWidth() * MONOSPACE)
            space = board.getMaxCharCount(1) * MONOSPACE - labelLength
            value = display.FlapSection(space, "alphabet" if isText else "pixel", False, False)
            if not isText:
                value = value.wideFlaps()
            layout.configure(key, [display.FlapSection(labelLength, "alphabet", False, True), value])

    return [Heat(), LiquidLevel(), Fuel(), Cooler(), ReactorSize(), ReactorSummary()]


def register(ctx):
    display = ctx.ext.display
    for source in _sources(display):
        display.registerSource(source.ID, source)
        for block in (Reactor.CASING, Reactor.CONTROLLER):
            display.attachSource(block, source.ID)
