import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "tools"))

import pytest

import lint
from conftest import assert_menu_centred, panel_span

ROOT = Path(__file__).resolve().parent.parent
BESPOKE = {
    "DialogContextMenu.xml",
    "DialogSelect.xml",
    "DialogConfirm.xml",
    "DialogNotification.xml",
    "DialogBusy.xml",
}

# name, window condition, how to open, control that must hold focus (None = no focus, e.g. toast)
DIALOGS = [
    ("contextmenu", "Window.IsActive(contextmenu)", ("dialog", "contextmenu"), 1000),
    ("select", "Window.IsActive(selectdialog)", ("dialog", "select"), 3),
    ("multiselect", "Window.IsActive(selectdialog)", ("dialog", "multiselect"), 3),
    ("yesno", "Window.IsActive(yesnodialog)", ("dialog", "yesno"), None),
    ("ok", "Window.IsActive(okdialog)", ("dialog", "ok"), None),
    ("progress", "Window.IsActive(progressdialog)", ("dialog", "progress"), None),
    ("notification", "Window.IsActive(notification)", ("builtin", "Notification(Fusion test,Notification body text,4000)"), None),
    ("busy", "Window.IsActive(busydialognocancel)", ("builtin", "ActivateWindow(busydialognocancel)"), None),
    ("progressbg", "Window.IsVisible(extendedprogressdialog)", ("dialog", "progressbg"), None),
]


def test_bespoke_dialogs_pass_strict_lint():
    listed = {l.strip() for l in (ROOT / "tools" / "bespoke.txt").read_text().splitlines()}
    assert BESPOKE <= listed
    assert [f for f in lint.run(ROOT, listed, strict_only=True)] == []


def test_includes_fusion_registered():
    assert 'file="Includes_Fusion.xml"' in (ROOT / "xml" / "Includes.xml").read_text()
    text = (ROOT / "xml" / "Includes_Fusion.xml").read_text()
    for name in ("DialogPanel", "DialogRow", "PrimaryButton", "SecondaryButton"):
        assert f'<include name="{name}"' in text


def _open(kodi, how):
    kind, value = how
    if kind == "dialog":
        kodi.rpc("Addons.ExecuteAddon", {"addonid": kodi.HELPER, "params": {"dialog": value}})
    else:
        kodi.builtin(value)


@pytest.mark.parametrize("name,active,how,focus_id", DIALOGS, ids=[d[0] for d in DIALOGS])
def test_dialog_opens_renders_and_closes(kodi, name, active, how, focus_id):
    mark = kodi.log_mark()
    _open(kodi, how)
    assert kodi.wait_for(active, 8), f"{name} did not open"
    time.sleep(0.8)  # let the open animation finish
    if focus_id is not None:
        # context menu buttons are cloned from template 1000 into list 996, so accept the 996 group itself
        assert kodi.cond(f"ControlGroup(996).HasFocus") if name == "contextmenu" else kodi.cond(f"Control.HasFocus({focus_id})")
    shot = kodi.screenshot(f"05-dialog-{name}")
    if name in ("yesno", "ok", "progress"):
        # the drawn panel, measured in its left margin: as tall as its layout (a fill that ran on to the
        # progress dialog's height left a gap under the buttons) and centred
        height = _constant("confirm_bar_h" if name == "progress" else "confirm_h")
        top, bottom = panel_span(shot, 0.25)
        assert abs((bottom - top) - height / 1080) < 0.01, (name, top, bottom)
        assert abs((top + bottom) / 2 - 0.5) < 0.01, (name, top, bottom)
    if name == "yesno":
        assert kodi.cond("Control.IsVisible(10)") and kodi.cond("Control.IsVisible(11)")
    if name == "progress":
        assert kodi.cond("Control.IsVisible(20)")
    if name == "progressbg":
        kodi.builtin("SetProperty(fusion_test_stop,1,home)")
    elif name in ("notification", "busy"):
        kodi.builtin("Dialog.Close(all,true)")
    else:
        kodi.press("Back")
    assert kodi.wait_for(f"!{active}", 6), f"{name} did not close"
    assert kodi.log_errors_since(mark) == []


def test_context_menu_from_home_widget_stays_on_screen(kodi):
    mark = kodi.log_mark()
    kodi.builtin("ActivateWindow(home)")
    assert kodi.wait_for("Window.IsActive(home)", 5)
    kodi.builtin("SetFocus(5300)")  # Recently added movies widget
    assert kodi.wait_for("Control.HasFocus(5300)", 3), "Home widget 5300 has no items to focus"
    kodi.press("ContextMenu")
    assert kodi.wait_for("Window.IsActive(contextmenu)", 5)
    time.sleep(0.8)
    assert_menu_centred(kodi.screenshot("05-contextmenu-home-widget"))
    kodi.press("Back")
    assert kodi.wait_for("!Window.IsActive(contextmenu)", 5)
    assert kodi.log_errors_since(mark) == []


def _constant(name):
    import xml.etree.ElementTree as ET
    root = ET.parse(ROOT / "xml" / "Constants.xml").getroot()
    return int(next(c.text for c in root.iter("constant") if c.get("name") == name))


def test_media_source_buttons_fit_beside_the_path_box():
    """Add/Edit source: Browse/Add/Remove stay beside the path box (no overlap with it or the name label
    under it), and OK/Cancel have a gap. Fusion's buttons have no padding in their texture, unlike
    Estuary's, so Estuary's 100-high buttons and -7 gaps overlapped here."""
    import xml.etree.ElementTree as ET
    root = ET.parse(ROOT / "xml" / "DialogMediaSource.xml").getroot()
    box = next(i for i in root.iter("control") if i.get("type") == "image" and i.findtext("height") == "285")
    box_right = int(box.findtext("left")) + int(box.findtext("width"))
    box_bottom = int(box.findtext("top")) + int(box.findtext("height"))
    column = next(g for g in root.iter("control") if g.get("id") == "9000")
    buttons = column.findall("include")
    assert len(buttons) == 3
    height = 3 * _constant("button_h") + 2 * int(column.findtext("itemgap"))
    assert int(column.findtext("left")) >= box_right + 12, "buttons touch the path box"
    assert int(column.findtext("top")) + height <= box_bottom, "buttons run below the path box"
    name_label = next(i for i in root.iter("control") if i.get("type") == "label" and i.findtext("label") == "$LOCALIZE[1022]")
    assert int(name_label.findtext("top")) >= box_bottom, "name label overlaps the button column"
    ok_cancel = next(g for g in root.iter("control") if g.get("id") == "9001")
    assert int(ok_cancel.findtext("itemgap") or 0) >= 12, "OK and Cancel touch"


def _open_movies(kodi):
    """Open the movie library from Home; returns the folder's view name for _restore_view."""
    for _ in range(3):  # a menu left open by an earlier failure
        if not kodi.cond("System.HasActiveModalDialog"):
            break
        kodi.action("back")
        time.sleep(0.4)
    kodi.rpc("GUI.ActivateWindow", {"window": "home"})
    assert kodi.wait_for("Window.IsActive(home)", 8)
    kodi.rpc("GUI.ActivateWindow", {"window": "videos", "parameters": ["videodb://movies/titles/", "return"]})
    assert kodi.wait_for("Window.IsActive(10025) + Container.Content(movies)", 20)
    return kodi.info("Container.Viewmode")["Container.Viewmode"]


def _menu_in_view(kodi, view):
    """Show the open movie folder in `view` and open the first movie's context menu."""
    kodi.builtin(f"Container.SetViewMode({view})")
    assert kodi.wait_for(f"Control.IsVisible({view})", 5), f"view {view} not available"
    time.sleep(1)
    kodi.builtin(f"SetFocus({view},0,absolute)")
    assert kodi.wait_for(f"Control.HasFocus({view})", 3)
    kodi.press("ContextMenu")
    assert kodi.wait_for("Window.IsActive(contextmenu)", 5)
    time.sleep(0.8)


def _restore_view(kodi, name):
    """Put the movie folder back on the view it had, also after a failure (the library tests expect the
    default views, and Kodi keeps the view per folder)."""
    if kodi.cond("Window.IsActive(contextmenu)"):
        kodi.press("Back")
        assert kodi.wait_for("!Window.IsActive(contextmenu)", 5)
    for view in (50, 51, 52, 53, 54, 55, 56, 57, 58, 59, 60, 61, 62, 63):
        kodi.builtin(f"Container.SetViewMode({view})")
        time.sleep(0.4)
        if kodi.info("Container.Viewmode")["Container.Viewmode"] == name:
            return


def test_context_menu_centred_from_a_side_list(kodi):
    """Media info 2 keeps its list on the left; Kodi centres its context menu on the focused control,
    the skin must still show the menu in the middle of the screen."""
    previous = _open_movies(kodi)
    try:
        _menu_in_view(kodi, 60)
        assert_menu_centred(kodi.screenshot("05-contextmenu-media-info-2"))
    finally:
        _restore_view(kodi, previous)


def test_long_context_menu_fits_and_scrolls(kodi):
    """A menu longer than 10 entries keeps the 10-row panel clear of the screen edges and centred,
    scrolls, and shows an arrow on each side that has more entries."""
    for _ in range(3):
        if not kodi.cond("System.HasActiveModalDialog"):
            break
        kodi.action("back")
        time.sleep(0.4)
    kodi.rpc("Addons.ExecuteAddon", {"addonid": kodi.HELPER, "params": {"dialog": "contextmenu", "count": "14"}})
    assert kodi.wait_for("Window.IsActive(contextmenu)", 8)
    time.sleep(0.8)
    try:
        top, bottom = assert_menu_centred(kodi.screenshot("05-contextmenu-long"))
        assert top > 0.05 and bottom < 0.95, (top, bottom)
        assert kodi.cond("Control.IsVisible(997)") and not kodi.cond("Control.IsVisible(998)"), "arrows at the top"
        kodi.press(*["Down"] * 13, wait=0.2)
        assert kodi.wait_for("Control.HasFocus(1014)", 3), kodi.focused()
        time.sleep(0.6)
        assert kodi.cond("Control.IsVisible(998)") and not kodi.cond("Control.IsVisible(997)"), "arrows at the end"
        kodi.screenshot("05-contextmenu-long-end")
    finally:
        kodi.press("Back")
        kodi.wait_for("!Window.IsActive(contextmenu)", 5)


@pytest.mark.parametrize("count", [1, 2, 5])
def test_short_context_menu_panel_fits_its_entries(kodi, count):
    """The panel is exactly as tall as the buttons plus its padding (count x row_h + 24 of 1080), however
    few entries the menu has."""
    for _ in range(3):
        if not kodi.cond("System.HasActiveModalDialog"):
            break
        kodi.action("back")
        time.sleep(0.4)
    kodi.rpc("Addons.ExecuteAddon", {"addonid": kodi.HELPER, "params": {"dialog": "contextmenu", "count": str(count)}})
    assert kodi.wait_for("Window.IsActive(contextmenu)", 8)
    time.sleep(0.8)
    try:
        top, bottom = assert_menu_centred(kodi.screenshot(f"05-contextmenu-{count}"))
        assert abs((bottom - top) - (84 * count + 24) / 1080) < 0.01, (top, bottom)
    finally:
        kodi.press("Back")
        kodi.wait_for("!Window.IsActive(contextmenu)", 5)


def test_confirm_dialog_is_short_without_a_progress_bar():
    """Yes/no and OK get the short panel with three lines; the progress dialog's panel holds five, because
    Trakt's sync sends three lines and a long show title wraps (three lines cut the last one in half).
    The sizes add up from the layout, and the slides follow from the two panel heights."""
    import xml.etree.ElementTree as ET
    root = ET.parse(ROOT / "xml" / "DialogConfirm.xml").getroot()
    text = next(c for c in root.iter("control") if c.get("id") == "9")
    buttons = next(c for c in root.iter("control") if c.get("id") == "9000")
    bar = next(c for c in root.iter("control") if c.get("id") == "20")
    top, line, descender = int(text.findtext("top")), _constant("plot_line_h"), _constant("plot_descender")
    assert _constant("confirm_text_h") == 3 * line + descender
    assert _constant("confirm_bar_text_h") == 5 * line + descender
    assert bar.findtext("top") == "confirm_bar_top" and buttons.findtext("top") == "confirm_bar_buttons_top"
    assert _constant("confirm_bar_top") == top + _constant("confirm_bar_text_h") + 24
    assert _constant("confirm_bar_h") == _constant("confirm_bar_buttons_top") + _constant("button_h") + 40
    assert _constant("confirm_h") == top + _constant("confirm_text_h") + 24 + _constant("button_h") + 40
    difference = _constant("confirm_bar_h") - _constant("confirm_h")
    assert buttons.find("animation").get("end") == f"0,-{difference}"
    group = root.find("controls/control")
    assert group.find("animation").get("end") == f"0,{difference // 2}"
    assert _constant("confirm_h") < 400, "a question should not get the old 460-high panel"
