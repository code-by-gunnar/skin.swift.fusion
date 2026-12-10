import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "tools"))

import pytest

import lint

ROOT = Path(__file__).resolve().parent.parent
MORE = 1120  # Custom_1120_More.xml (1100 is Estuary's add-on launcher)
RAIL_LOAD = 20  # embuary plugin rails can be slow on first load

# tab button id, expected window, expected folder path prefix
TABS = [
    pytest.param(9010, 10000, None, id="home"),
    pytest.param(9011, 10025, "videodb://movies", id="movies"),
    pytest.param(9012, 10025, "videodb://tvshows", id="tvshows"),
    pytest.param(9013, 1121, None, id="search",
                 marks=pytest.mark.skip(reason="Search window 1121 is created in Task 10")),
    pytest.param(9014, MORE, None, id="more"),
    pytest.param(9015, 10004, None, id="settings"),
]

# position in the More panel, expected window, expected folder path prefix
MORE_ITEMS = [
    pytest.param(0, 10502, None, id="music"),
    pytest.param(1, 10040, None, id="addons"),
    pytest.param(2, 10002, None, id="pictures"),
    pytest.param(3, "tv", None, id="tv"),
    pytest.param(4, 10060, None, id="favourites"),
    pytest.param(5, 12600, None, id="weather"),
    pytest.param(6, 10025, "sources://video/", id="files"),
]


def _home(kodi):
    # JSON-RPC, not the helper's builtin: helper scripts run async, so a late ActivateWindow(home)
    # could land after the test's next builtin.
    kodi.rpc("GUI.ActivateWindow", {"window": "home"})
    assert kodi.wait_for("Window.IsActive(home) + !System.HasActiveModalDialog", 8)


@pytest.fixture(autouse=True)
def back_home(kodi):
    """Leave every test on Home, so the next test (and the next session's fixture) starts there."""
    yield
    kodi.rpc("GUI.ActivateWindow", {"window": "home"})
    kodi.wait_for("Window.IsActive(home)", 8)


def _rail_count(kodi, rail):
    return int(kodi.info(f"Container({rail}).NumItems")[f"Container({rail}).NumItems"] or 0)


def test_home_more_and_power_menu_pass_strict_lint():
    listed = {l.strip() for l in (ROOT / "tools" / "bespoke.txt").read_text().splitlines()}
    assert {"Home.xml", "Custom_1120_More.xml", "DialogButtonMenu.xml"} <= listed
    assert lint.run(ROOT, listed, strict_only=True) == []


def test_rails_populated(kodi, library):
    mark = kodi.log_mark()
    _home(kodi)
    assert kodi.wait_for("Integer.IsGreater(Container(5100).NumItems,3)", RAIL_LOAD), "Continue watching < 4 items"
    n = _rail_count(kodi, 5100)
    types = {kodi.info(f"Container(5100).ListItemAbsolute({i}).DBType")[f"Container(5100).ListItemAbsolute({i}).DBType"]
             for i in range(n)}
    assert {"movie", "episode"} <= types
    assert kodi.wait_for("Integer.IsGreater(Container(5200).NumItems,0)", RAIL_LOAD), "Next up empty"
    keys = [f"Container(5200).ListItemAbsolute(0).{p}" for p in ("TVShowTitle", "Season", "Episode")]
    first = kodi.info(*keys)
    assert [first[k] for k in keys] == ["Andor", "1", "3"]
    assert kodi.wait_for("Integer.IsGreater(Container(5300).NumItems,0)", RAIL_LOAD)
    assert kodi.cond("Control.IsVisible(5100)") and kodi.cond("Control.IsVisible(5200)")
    kodi.builtin("SetFocus(5100)")
    assert kodi.wait_for("Control.HasFocus(5100)", 3)
    time.sleep(1.5)  # let artwork load
    kodi.screenshot("06-home-continue")
    assert kodi.log_errors_since(mark) == []


def test_lower_rails_and_tab_focus(kodi, library):
    _home(kodi)
    assert kodi.wait_for("Integer.IsGreater(Container(5500).NumItems,0)", RAIL_LOAD), "Unwatched movies empty"
    kodi.builtin("SetFocus(5500)")
    assert kodi.wait_for("Control.HasFocus(5500)", 3)
    time.sleep(1.5)
    kodi.screenshot("06-home-lower-rails")
    kodi.builtin("SetFocus(9011)")
    assert kodi.wait_for("Control.HasFocus(9011)", 3)
    time.sleep(1.0)
    kodi.screenshot("06-home-tab-focus")


def test_empty_rails_hidden(kodi, library):
    library.restore()
    try:
        _home(kodi)
        assert kodi.wait_for("!Control.IsVisible(5100) + !Control.IsVisible(5200)", RAIL_LOAD)
        assert kodi.cond("Control.IsVisible(5300)")
    finally:
        library.seed()


def test_tile_opens_info(kodi, library):
    _home(kodi)
    assert kodi.wait_for("Integer.IsGreater(Container(5300).NumItems,0)", RAIL_LOAD)
    kodi.builtin("SetFocus(5300)")
    assert kodi.wait_for("Control.HasFocus(5300)", 3)
    kodi.press("Select")
    assert kodi.wait_for("Window.IsActive(12003)", 8)
    kodi.press("Back")
    assert kodi.wait_for("Window.IsActive(home)", 8)
    assert kodi.window() == 10000


@pytest.mark.parametrize("tab,win,path", TABS)
def test_tabs_reach(kodi, tab, win, path):
    mark = kodi.log_mark()
    _home(kodi)
    if tab == 9010:  # Home tab: start from More so there is somewhere to come back from
        kodi.builtin(f"ActivateWindow({MORE})")
        assert kodi.wait_for(f"Window.IsActive({MORE})", 8)
    kodi.builtin(f"SetFocus({tab})")
    assert kodi.wait_for(f"Control.HasFocus({tab})", 3)
    kodi.press("Select")
    assert kodi.wait_for(f"Window.IsActive({win})", 8), f"tab {tab} did not open {win}"
    if path:
        assert kodi.wait_for(f"String.StartsWith(Container.FolderPath,{path})", 8)
    if win == MORE:
        assert kodi.cond("Control.IsVisible(9000)")  # the top bar travels with the tab
    if win != 10000:
        kodi.press("Back")
    assert kodi.wait_for("Window.IsActive(home)", 8)
    assert kodi.log_errors_since(mark) == []


# Inherited Estuary windows with known log noise, fixed in the Task 11 sweep.
INHERITED_NOISE = ("Control 15100 in window 12600 has been asked to focus",)


@pytest.mark.parametrize("pos,win,path", MORE_ITEMS)
def test_more_reaches_all(kodi, pos, win, path):
    if win == "tv":  # without a PVR add-on, Live TV offers the PVR client list (as Estuary does)
        win = 10700 if kodi.cond("System.HasPVRAddon") else 10040
    mark = kodi.log_mark()
    _home(kodi)
    kodi.builtin(f"ActivateWindow({MORE})")
    assert kodi.wait_for(f"Window.IsActive({MORE})", 8)
    kodi.builtin(f"SetFocus(6000,{pos},absolute)")
    assert kodi.wait_for(f"Integer.IsEqual(Container(6000).CurrentItem,{pos + 1})", 3)
    if pos == 0:
        time.sleep(0.8)
        kodi.screenshot("06-more")
    kodi.press("Select")
    assert kodi.wait_for(f"Window.IsActive({win})", 8), f"More item {pos} did not open {win}"
    if path:
        assert kodi.wait_for(f"String.StartsWith(Container.FolderPath,{path})", 8)
    kodi.press("Back")
    assert kodi.wait_for(f"Window.IsActive({MORE})", 8), (kodi.window(), kodi.info("Container.FolderPath"))
    errors = [e for e in kodi.log_errors_since(mark) if not any(n in e for n in INHERITED_NOISE)]
    assert errors == []


def test_power_opens_shutdown_menu(kodi):
    _home(kodi)
    kodi.builtin("SetFocus(9020)")
    assert kodi.wait_for("Control.HasFocus(9020)", 3)
    kodi.press("Select")
    assert kodi.wait_for("Window.IsActive(shutdownmenu)", 5)
    time.sleep(0.8)
    kodi.screenshot("06-power-menu", use_builtin=True)
    kodi.press("Back")
    assert kodi.wait_for("!Window.IsActive(shutdownmenu)", 5)
