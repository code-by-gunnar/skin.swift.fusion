"""Inherited Estuary windows (tests/windows.txt): each opens, logs no skin error, and is screenshot
to screenshots/inherited/<name>.png for review."""
import time
from pathlib import Path

import pytest

WINDOWS = Path(__file__).resolve().parent / "windows.txt"
# extra screenshots with a given control focused: the numeric pad's arrow circle sits next to its
# Backspace/Done panel
FOCUS_SHOTS = {"numeric": 22}


def _entries():
    for line in WINDOWS.read_text().splitlines():
        if line.strip() and not line.startswith("#"):
            name, active, how = line.split()
            yield pytest.param(name, active, how, id=name)


@pytest.fixture(autouse=True)
def back_home(kodi):
    yield
    for _ in range(4):
        if not kodi.cond("System.HasActiveModalDialog"):
            break
        kodi.action("back")
        time.sleep(0.4)
    kodi.rpc("GUI.ActivateWindow", {"window": "home"})
    kodi.wait_for("Window.IsActive(home)", 8)


def _addon_info(kodi):
    """Add-on information for an installed add-on: the add-on browser's skin list, Info on an item."""
    kodi.rpc("GUI.ActivateWindow", {"window": "addonbrowser", "parameters": ["addons://user/xbmc.gui.skin/", "return"]})
    assert kodi.wait_for("Window.IsActive(addonbrowser) + Integer.IsGreater(Container.NumItems,0)", 8)
    time.sleep(0.5)
    if kodi.cond("ListItem.IsParentFolder"):
        kodi.press("Right")  # a grid of cards: the first add-on is beside "..", not below it
    kodi.press("Info")


def _pvr(kodi, window):
    kodi.rpc("GUI.ActivateWindow", {"window": window})
    if not kodi.cond("System.HasPVRAddon"):
        # No PVR client on this Mac: Kodi stays put; Estuary shows the same "no PVR" state.
        pytest.skip("no PVR add-on: Kodi does not open the PVR windows")


def _slider(kodi):
    kodi.rpc("GUI.ActivateWindow", {"window": "sliderdialog"})


def _open(kodi, name, how):
    kind, _, value = how.partition(":")
    if kind == "window":
        window, *params = value.split(",")
        kodi.rpc("GUI.ActivateWindow", {"window": window, **({"parameters": params} if params else {})})
    elif kind == "dialog":
        kodi.rpc("Addons.ExecuteAddon", {"addonid": kodi.HELPER, "params": {"dialog": value}})
    elif value == "addoninfo":
        _addon_info(kodi)
    elif value == "pvr":
        _pvr(kodi, name)
    elif value == "slider":
        _slider(kodi)
    else:
        raise ValueError(how)


@pytest.mark.parametrize("name,active,how", list(_entries()))
def test_inherited_window(kodi, name, active, how):
    kodi.rpc("GUI.ActivateWindow", {"window": "home"})
    assert kodi.wait_for("Window.IsActive(home) + !System.HasActiveModalDialog", 8)
    mark = kodi.log_mark()
    _open(kodi, name, how)
    assert kodi.wait_for(f"Window.IsActive({active})", 8), f"{name}: {active} not active ({kodi.window()})"
    time.sleep(1.2)  # open animations, lists filled
    if kodi.info("System.CurrentControlId")["System.CurrentControlId"] in ("", "0"):
        kodi.press("Down")  # windows opened from a script focus nothing until the first key
    if kodi.info("System.CurrentControlId")["System.CurrentControlId"] not in ("", "0"):
        kodi.assert_focus_visible(name)
    kodi.screenshot(f"inherited/{name}", use_builtin=True)
    if name in FOCUS_SHOTS:
        kodi.builtin(f"SetFocus({FOCUS_SHOTS[name]})")
        assert kodi.wait_for(f"Control.HasFocus({FOCUS_SHOTS[name]})", 3)
        time.sleep(0.4)
        kodi.screenshot(f"inherited/{name}-focus", use_builtin=True)
    assert kodi.log_errors_since(mark) == []
