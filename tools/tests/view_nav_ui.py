# UI run of the viewport's Move, Zoom and Rotate icons (bars.BLENDA4D_OT_view_nav): press on each icon and drag; the view
# must pan, zoom or orbit. Then in four views: the Top view pans and zooms, and its Rotate icon does nothing (side views
# stay flat), while the Perspective view still orbits. B4D_STYLE=MODERN runs it in the Modern style (its header icons must sit in the same slots).
#   BLENDER_USER_CONFIG=<scratch> B4D_OUT=<scratch> Blender --factory-startup --enable-event-simulate --window-geometry 100 60 1700 1000 \
#       --python tools/tests/view_nav_ui.py
# Prints "B4D NAV ok ..." per check and "B4D NAV FAIL ..." for every check that does not hold; "B4D NAV slots" gives the row and
# the window pixels of the three slots (nav_full.png is the window).
import os
import runpy

import bpy

os.environ["B4D_STEPS"] = "wait"
HERE = os.path.dirname(os.path.abspath(__file__))
ns = runpy.run_path(os.path.join(HERE, "..", "try_ui.py"))
PLAN, _shot, OUT = ns["PLAN"], ns["shot"], ns["OUT"]
STYLE = os.environ.get("B4D_STYLE", "CLASSIC")
_k = {}


def win():
    return bpy.context.window_manager.windows[0]


def check(name, ok):
    print("B4D NAV", "ok" if ok else "FAIL", STYLE, name, flush=True)


def view():
    from blenda4d import build, quadview
    if _k.get("corner"):                                  # one of the four views
        return next(a for a in quadview.views(win().screen) if quadview.corner_of(a, win().screen) == _k["corner"])
    return build.biggest_view(win().screen)


def row():
    """The viewport's icon row (the tool header; the header holds the tabs)."""
    a = view()
    return max((r for r in a.regions if r.type in {"TOOL_HEADER", "HEADER"} and r.height > 1),
               key=lambda r: (r.type == "TOOL_HEADER", r.width))


def slot(k):
    """The middle of an icon as it is drawn, read from a picture of the window: k counts from the right, 0 is the
    four-views button. Not worked out from the interface scale, which is what the operator does and could get wrong."""
    import numpy as np
    r, scale = row(), bpy.context.preferences.system.ui_scale
    path = os.path.join(OUT, "nav_icons.png")
    with bpy.context.temp_override(window=win()):
        bpy.ops.wm.redraw_timer(type="DRAW_WIN_SWAP", iterations=2)
        bpy.ops.screen.screenshot(filepath=path)
    img = bpy.data.images.load(path)
    w, h = img.size
    px = np.empty(w * h * 4, dtype=np.float32)
    img.pixels.foreach_get(px)
    bpy.data.images.remove(img)
    x0 = r.x + r.width - int(110 * scale)
    strip = px.reshape(h, w, 4)[r.y + int(4 * scale):r.y + r.height - int(4 * scale), x0:r.x + r.width - int(4 * scale), :3].mean(axis=2)
    lit = np.flatnonzero((np.abs(strip - np.median(strip)) > 0.15).any(axis=0))
    icons = np.split(lit, np.flatnonzero(np.diff(lit) > 3 * scale) + 1)      # columns with something in them, icon by icon
    return int(x0 + (icons[-1 - k][0] + icons[-1 - k][-1]) // 2), int(r.y + r.height // 2)


def state():
    r3d = view().spaces.active.region_3d
    return tuple(r3d.view_location), tuple(r3d.view_rotation), r3d.view_distance


def drag(k):
    def go():
        x, y = slot(k)
        w = win()
        _k["before"] = state()
        w.event_simulate("MOUSEMOVE", "NOTHING", x=x, y=y)
        w.event_simulate("LEFTMOUSE", "PRESS", x=x, y=y)
        for i in range(1, 9):
            w.event_simulate("MOUSEMOVE", "NOTHING", x=x + 10 * i, y=y - 6 * i)
        w.event_simulate("LEFTMOUSE", "RELEASE", x=x + 80, y=y - 48)
    return go


def changed(what):
    def go():
        b, a = _k["before"], state()
        moved = {"PAN": b[0] != a[0], "ORBIT": b[1] != a[1], "ZOOM": abs(b[2] - a[2]) > 1e-4}
        check(what + " drag changes the view that way", moved[what])
        others = [k for k, v in moved.items() if v and k != what and not (what == "ORBIT" and k == "PAN")]
        check(what + " drag changes nothing else", not others)
    return go


def stays():
    check("ORBIT drag leaves a side view as it is", _k["before"] == state())
    check(f"...without an error {_k['errors']}", not _k["errors"])


def watch():
    """Keep what the icons' operator raises: Blender only prints it."""
    from blenda4d import bars
    cls, _k["errors"] = bars.BLENDA4D_OT_view_nav, []
    invoke = cls.invoke

    def watched(self, context, event):
        try:
            return invoke(self, context, event)
        except Exception as ex:
            _k["errors"].append(str(ex).strip())
            raise
    cls.invoke = watched


def four():
    a = view()
    with bpy.context.temp_override(window=win(), screen=win().screen, area=a, region=next(r for r in a.regions if r.type == "WINDOW")):
        bpy.ops.blenda4d.quad_view()


def corner(name):
    return lambda: _k.update(corner=name)


def mark():
    """The header's right end, with a mark under each slot."""
    with bpy.context.temp_override(window=win()):
        bpy.ops.wm.redraw_timer(type="DRAW_WIN_SWAP", iterations=2)
    _shot("nav_full")
    r = row()
    print("B4D NAV slots", STYLE, r.type, r.x, r.y, r.width, r.height, win().height, [slot(k) for k in (3, 2, 1)], flush=True)


def style():
    from blenda4d import style as st
    st.choose(STYLE)


W = [lambda: None] * 8
PLAN += [style] + W + [mark]
for k, what in ((3, "PAN"), (2, "ZOOM"), (1, "ORBIT")):
    PLAN += [drag(k)] + W[:4] + [changed(what)]
PLAN += [watch, four] + W + [corner("TOP"), lambda: check("the Top view is locked", view().spaces.active.region_3d.lock_rotation)]
for k, what in ((3, "PAN"), (2, "ZOOM")):
    PLAN += [drag(k)] + W[:4] + [changed(what)]
PLAN += [drag(1)] + W[:4] + [stays, corner("PERSP"), drag(1)] + W[:4] + [changed("ORBIT")]
PLAN += [lambda: open(os.path.join(OUT, "nav_done.txt"), "w").write("ok"), lambda: bpy.ops.wm.quit_blender()]
