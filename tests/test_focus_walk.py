"""Remote-only focus walk over every bespoke window (Review Focus 1).

Each window is opened, then every arrow key is pressed up to WALK times (a direction stops early once
focus stops moving). After every press something must be focused, visible and enabled, and the
window must not change. Back then returns to the window it was opened from.
DialogNotification and DialogBusy take no focus (a toast and a spinner), so they are not walked.
"""
import time

import pytest

from conftest import Restore
from test_info import INFO, WATCHED, _episode_info, _movie, _movie_info, _show_info, _show_with
from test_library import SHOWS, _open as open_library, _set_view, _view as library_view
from test_search import RAILS as SEARCH_RAILS, SEARCH, _open as open_search, _type

WALK = 15
ARROWS = ("Up", "Down", "Left", "Right")
RAIL_LOAD = 20
MORE = 1120
HOME_RAILS = (5100, 5200, 5300, 5400, 5500)


@pytest.fixture(autouse=True)
def back_home(kodi):
    yield
    for _ in range(4):
        if not kodi.cond("System.HasActiveModalDialog"):
            break
        kodi.action("back")
        time.sleep(0.4)
    if kodi.cond("Player.HasMedia"):
        kodi.rpc("Player.Stop", {"playerid": 1})
        kodi.wait_for("!Player.HasMedia", 10)
    kodi.rpc("GUI.ActivateWindow", {"window": "home"})
    kodi.wait_for("Window.IsActive(home)", 8)


def _focus(kodi):
    """(focused control id, focused item/control label) in one request."""
    got = kodi.info("System.CurrentControlId", "System.CurrentControl")
    return int(got["System.CurrentControlId"] or 0), got["System.CurrentControl"]


def walk(kodi, active, where):
    """Press each arrow up to WALK times (stopping once focus has not moved for two presses). After
    every press: something is focused, it is visible and enabled, `active` is still the window, and
    a focused Home rail is one that is shown."""
    for key in ARROWS:
        last, still = _focus(kodi), 0
        for i in range(WALK):
            kodi.press(key, wait=0.15)
            now = _focus(kodi)
            cid, at = now[0], f"{where}: {key} #{i + 1}"
            # a mouse moved over Kodi's window unfocuses controls; say so if that is why
            assert cid != 0, f"{at}: nothing focused (mouse pointer active: {kodi.cond('Window.IsActive(pointer)')})"
            shown = f"Control.IsVisible({cid + 1}) + " if cid in HOME_RAILS else ""
            assert kodi.cond(f"{shown}Control.IsVisible({cid}) + Control.IsEnabled({cid}) + {active}"), \
                f"{at}: focus on hidden/disabled {cid}, or left the window ({kodi.window()})"
            still = still + 1 if now == last else 0
            if still == 2:
                break
            last = now


def back_to(kodi, condition, where):
    kodi.press("Back")
    assert kodi.wait_for(condition, 8), f"{where}: Back did not return ({kodi.window()})"


def _home(kodi):
    kodi.rpc("GUI.ActivateWindow", {"window": "home"})
    assert kodi.wait_for("Window.IsActive(home) + !System.HasActiveModalDialog", 8)


def test_home(kodi, library):
    _home(kodi)
    assert kodi.wait_for("Integer.IsGreater(Container(5100).NumItems,0)", RAIL_LOAD)
    kodi.builtin("SetFocus(9010)")
    assert kodi.wait_for("Control.HasFocus(9010)", 3)
    walk(kodi, "Window.IsActive(home)", "home top bar")
    kodi.builtin("SetFocus(5100)")
    assert kodi.wait_for("Control.HasFocus(5100)", 3)
    walk(kodi, "Window.IsActive(home)", "home rails")


@pytest.mark.parametrize("view", [50, 51, 52, 53])
def test_library_view(kodi, view):
    _home(kodi)
    if view == 53:
        sid, _ = _show_with(kodi, lambda s: 1 in s)
        path, content = f"{SHOWS}{sid}/1/", "episodes"
    else:
        path, content = SHOWS, "tvshows"
    open_library(kodi, path, content)
    before = library_view(kodi)
    _set_view(kodi, view)
    try:
        kodi.builtin(f"SetFocus({view})")
        assert kodi.wait_for(f"Control.HasFocus({view})", 3)
        walk(kodi, "Window.IsActive(10025)", f"view {view}")
    finally:
        # Kodi saves the view per folder type: put back the one the content had, or later tests
        # (test_library's default views) see this walk's view
        _set_view(kodi, before)
    back_to(kodi, "Window.IsActive(home)", f"view {view}")  # opened with "return"


@pytest.mark.parametrize("kind", ["movie", "show", "episode"])
def test_info(kodi, kind):
    if kind == "movie":
        _movie_info(kodi, _movie(kodi)["movieid"])
    else:
        sid, _ = _show_with(kodi, lambda s: 1 in s)
        if kind == "show":
            _show_info(kodi, sid)
        else:
            ep = kodi.rpc("VideoLibrary.GetEpisodes", {"tvshowid": sid, "season": 1, "limits": {"start": 0, "end": 1}})
            _episode_info(kodi, sid, 1, ep["episodes"][0]["episodeid"])
    walk(kodi, f"Window.IsActive({INFO})", f"info {kind}")
    back_to(kodi, f"!Window.IsActive({INFO}) + Window.IsActive(10025)", f"info {kind}")


def test_osd(kodi):
    from test_osd import MOVIE, START_PERCENT
    movieid = kodi.rpc("VideoLibrary.GetMovies", {"filter": {"field": "title", "operator": "is", "value": MOVIE}})["movies"][0]["movieid"]
    restore = Restore(kodi, movieid)
    try:
        kodi.rpc("Player.Open", {"item": {"movieid": movieid}, "options": {"resume": False}})
        assert kodi.wait_for("Player.HasVideo + Player.Playing + Integer.IsGreater(Player.TimeRemaining,0)", 30)
        kodi.rpc("Player.Seek", {"playerid": 1, "value": {"percentage": START_PERCENT}})
        assert kodi.wait_for("Window.IsActive(fullscreenvideo) + !Player.Caching", 15)
        kodi.action("osd")
        assert kodi.wait_for("Window.IsActive(videoosd)", 5)
        kodi.action("pause")  # the OSD stays up while paused
        assert kodi.wait_for("Player.Paused", 3)
        walk(kodi, "Window.IsActive(videoosd)", "osd")
        back_to(kodi, "!Window.IsActive(videoosd) + Window.IsActive(fullscreenvideo)", "osd")
    finally:
        if kodi.cond("Player.HasMedia"):
            kodi.rpc("Player.Stop", {"playerid": 1})
            kodi.wait_for("!Player.HasMedia", 10)
        time.sleep(1)  # Kodi writes the resume point after the player stops
        restore()


def test_more(kodi):
    _home(kodi)
    kodi.builtin(f"ActivateWindow({MORE})")
    assert kodi.wait_for(f"Window.IsActive({MORE})", 8)
    walk(kodi, f"Window.IsActive({MORE})", "more")
    back_to(kodi, "Window.IsActive(home)", "more")


def test_search_rails(kodi):
    open_search(kodi)
    _type(kodi, "The")
    assert kodi.wait_for(" + ".join(f"Integer.IsGreater(Container({r}).NumItems,0)" for r in SEARCH_RAILS), 8)
    walk(kodi, f"Window.IsActive({SEARCH})", "search edit")
    for rail in SEARCH_RAILS:
        kodi.builtin(f"SetFocus({rail})")
        assert kodi.wait_for(f"Control.HasFocus({rail})", 3)
        walk(kodi, f"Window.IsActive({SEARCH})", f"search rail {rail}")
    back_to(kodi, "Window.IsActive(home)", "search")


DIALOGS = [
    ("contextmenu", "contextmenu", ("dialog", "contextmenu")),
    ("select", "selectdialog", ("dialog", "select")),
    ("multiselect", "selectdialog", ("dialog", "multiselect")),
    ("yesno", "yesnodialog", ("dialog", "yesno")),
    ("ok", "okdialog", ("dialog", "ok")),
    ("progress", "progressdialog", ("dialog", "progress")),
    ("shutdownmenu", "shutdownmenu", ("builtin", "ActivateWindow(shutdownmenu)")),
]


@pytest.mark.parametrize("name,window,how", DIALOGS, ids=[d[0] for d in DIALOGS])
def test_dialog(kodi, name, window, how):
    _home(kodi)
    kind, value = how
    if kind == "dialog":
        kodi.rpc("Addons.ExecuteAddon", {"addonid": kodi.HELPER, "params": {"dialog": value}})
    else:
        kodi.builtin(value)
    assert kodi.wait_for(f"Window.IsActive({window})", 8)
    time.sleep(0.6)
    if kodi.info("System.CurrentControlId")["System.CurrentControlId"] in ("", "0"):
        kodi.press("Down")  # a dialog opened from a script focuses nothing until the first key
    walk(kodi, f"Window.IsActive({window})", name)
    back_to(kodi, f"!Window.IsActive({window}) + Window.IsActive(home)", name)


def test_rail_emptied_while_focused(kodi, library):
    """Mark the only in-progress item watched from Info (remote keys only), Back to Home: the rail
    empties while it held focus; focus lands on something visible and the walk still works."""
    library.clear()
    movie = _movie(kodi)
    restore = Restore(kodi, movie["movieid"])
    try:
        kodi.rpc("VideoLibrary.SetMovieDetails", {"movieid": movie["movieid"], "resume": {"position": 600, "total": 3600},
                                                  "lastplayed": "2026-12-09 20:00:00"})
        kodi.builtin("SetProperty(EmbuaryWidgetUpdate,seed-%d,home)" % time.time())
        _home(kodi)
        assert kodi.wait_for("Integer.IsEqual(Container(5100).NumItems,1)", RAIL_LOAD)
        kodi.builtin("SetFocus(9010)")
        assert kodi.wait_for("Control.HasFocus(9010)", 3)
        kodi.press("Down")
        assert kodi.assert_focus_visible("down to continue watching") == 5100
        kodi.press("Select")
        assert kodi.wait_for(f"Window.IsActive({INFO})", 8)
        assert kodi.wait_for(f"String.IsEqual(Window({INFO}).Property(Watched),0)", 5)
        for _ in range(WALK):  # Right along the button row to the watched button
            if kodi.cond(f"Control.HasFocus({WATCHED})"):
                break
            kodi.press("Right")
            kodi.assert_focus_visible("right to watched")
        assert kodi.cond(f"Control.HasFocus({WATCHED})")
        kodi.press("Select")
        assert kodi.wait_for(f"String.IsEqual(Window({INFO}).Property(Watched),1)", 5)
        back_to(kodi, f"!Window.IsActive({INFO}) + Window.IsActive(home)", "info")
        assert kodi.wait_for("Integer.IsEqual(Container(5100).NumItems,0) + !Control.IsVisible(5101)", RAIL_LOAD)
        time.sleep(0.5)
        assert kodi.assert_focus_visible("home after mark watched") != 5100
        walk(kodi, "Window.IsActive(home)", "home after mark watched")
    finally:
        restore()
        library.seed()
