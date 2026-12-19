# -*- coding: utf-8 -*-

PONDER_API_MODULE = "arrisCreatePonderScripts.api.ponder"
MIN_API_VERSION = 4
GEOMETRY_API_VERSION = 7
NAMESPACE = "createnuclear"
PROVIDER_NAME = "机械动力：原子核动"
CONTROLLER = "createnuclear:reactor_controller"
BLUEPRINT = "createnuclear:reactor_blueprint_item"

TAG_ITEMS = [
    ("kinetic_sources", [CONTROLLER]),
    ("display_sources", [CONTROLLER]),
]

SCENES = [
    ("reactor_t1", "reactor_t1_ponder"),
    ("reactor_t2", "reactor_t2_ponder"),
    ("reactor_t3", "reactor_t3_ponder"),
    ("reactor_io_placement", "reactor_io_ponder"),
]
SCENE_ITEMS = [CONTROLLER, BLUEPRINT]

_CONTROLLER_TEXT = "反应堆控制器：反应堆的大脑，也是放进蓝图启动反应堆的地方"
_START_TEXT = "启动反应堆要有冷却液，以及照蓝图的排布放好的燃料棒；然后手持蓝图右键点击控制器"
_NOTE_TEXT = "注：输入输出口与警报器的作用和摆放见第4页。"


def _floors(scene, count, special):
    texts = {}
    floor = 0
    for index in range(1, count + 1):
        key = "%s.ponder.%s.text_%d" % (NAMESPACE, scene, index)
        if index in special:
            texts[key] = special[index]
        else:
            floor += 1
            texts[key] = "第%d层" % floor
    return texts


TRANSLATIONS = {
    "reactor_t1": dict(_floors("reactor_t1", 10, {5: _CONTROLLER_TEXT, 9: _START_TEXT, 10: _NOTE_TEXT}),
                       title="反应堆 T1"),
    "reactor_t2": dict(_floors("reactor_t2", 12, {6: _CONTROLLER_TEXT, 11: _START_TEXT, 12: _NOTE_TEXT}),
                       title="反应堆 T2"),
    "reactor_t3": dict(_floors("reactor_t3", 14, {7: _CONTROLLER_TEXT, 13: _START_TEXT, 14: _NOTE_TEXT}),
                       title="反应堆 T3"),
    "reactor_io_placement": {
        "title": "反应堆输入输出口：作用与摆放",
        "createnuclear.ponder.reactor_io_placement.text_1":
            "燃料棒输入口：存放加热棒或冷却棒。需要一根加热棒（燃料）给反应堆升温，再要一根冷却棒保持稳定",
        "createnuclear.ponder.reactor_io_placement.text_2":
            "第二个燃料棒输入口：所以至少要两个输入口！一个放加热棒，一个放冷却棒，防止爆炸",
        "createnuclear.ponder.reactor_io_placement.text_3": "流体输入口：还需要流体给反应堆降温，确保它不会爆炸",
        "createnuclear.ponder.reactor_io_placement.text_4": "警报器（可选）：反应堆变得不稳定、有爆炸危险时发出警报声",
        "createnuclear.ponder.reactor_io_placement.text_5":
            "应力输出器：把产生的能量引出来少不了它。可以放好几个，总能量由它们分摊",
        "createnuclear.ponder.reactor_io_placement.text_6": "这些方块可以替换任意一块不在棱上的反应堆机壳",
        "createnuclear.ponder.reactor_io_placement.text_7": "它们可以集中放在顶面或其他任意一个平面上",
    },
}


def fileId(scene):
    return "%s_%s" % (NAMESPACE, scene)


def exportTask(scene, structure):
    return "full %s:reactor/%s=%s" % (NAMESPACE, structure, fileId(scene))


def entityId(scene):
    return "%s:ponder_%s" % (NAMESPACE, fileId(scene))


def calls(timelines):
    out = [("registerProvider", (NAMESPACE, PROVIDER_NAME), {"iconItemId": CONTROLLER})]
    for tagId, items in TAG_ITEMS:
        out.append(("addToTag", (tagId, list(items)), {}))
    for scene, _structure in SCENES:
        name = fileId(scene)
        overrides = dict(TRANSLATIONS[scene])
        timeline = dict(timelines[scene], title=overrides.pop("title"))
        out.append(("registerScene", ("%s:%s" % (NAMESPACE, scene), list(SCENE_ITEMS), entityId(scene),
                                      "animation.ponder_%s.play" % name, timeline), {"textOverrides": overrides}))
    return out
