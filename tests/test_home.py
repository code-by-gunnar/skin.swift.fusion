import re
import sys
import time
import xml.etree.ElementTree as ET
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "tools"))

import pytest

import lint
from conftest import RESUME_SHOWS

ROOT = Path(__file__).resolve().parent.parent
XML = ROOT / "xml"
MORE = 1120  # Custom_1120_More.xml (1100 is Estuary's add-on launcher)
ADDONS_ROOT = "addons://"
RAIL_LOAD = 20  # embuary plugin rails can be slow on first load

# tab button id, expected window, expected folder path prefix
TABS = [
    pytest.param(9010, 10000, None, id="home"),
    pytest.param(9011, 10025, "videodb://movies", id="movies"),
    pytest.param(9012, 10025, "videodb://tvshows", id="tvshows"),
    pytest.param(9013, 1121, None, id="search"),
    pytest.param(9014, MORE, None, id="more"),
    pytest.param(9015, 10004, None, id="settings"),
]

# position in the More panel, expected window, expected folder path prefix
MORE_ITEMS = [
    pytest.param(0, 10502, None, id="music"),
    pytest.param(1, 10040, ADDONS_ROOT, id="addons"),
    pytest.param(2, 10001, "addons://sources/executable", id="programs"),
    pytest.param(3, 10002, None, id="pictures"),
    pytest.param(4, "tv", None, id="tv"),
    pytest.param(5, 1122, None, id="favourites"),
    pytest.param(6, 12600, None, id="weather"),
    pytest.param(7, 10025, "sources://video/", id="files"),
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


def _rail_shown(kodi, rail):
    """A rail is shown when its header (rail id + 1) is visible and its list can be used."""
    return kodi.cond(f"Control.IsVisible({rail + 1}) + Control.IsEnabled({rail})")


def _rail_count(kodi, rail):
    return int(kodi.info(f"Container({rail}).NumItems")[f"Container({rail}).NumItems"] or 0)


def test_home_more_and_power_menu_pass_strict_lint():
    listed = {l.strip() for l in (ROOT / "tools" / "bespoke.txt").read_text().splitlines()}
    assert {"Home.xml", "Custom_1120_More.xml", "DialogButtonMenu.xml"} <= listed
    assert lint.run(ROOT, listed, strict_only=True) == []


def _episodes(kodi, rail):
    """(show, season, episode) of a rail's episodes."""
    out = []
    for i in range(_rail_count(kodi, rail)):
        keys = [f"Container({rail}).ListItemAbsolute({i}).{p}" for p in ("DBType", "TVShowTitle", "Season", "Episode")]
        got = kodi.info(*keys)
        if got[keys[0]] == "episode":
            out.append(tuple(got[k] for k in keys[1:]))
    return out


def test_rails_populated(kodi, library):
    mark = kodi.log_mark()
    _home(kodi)
    assert kodi.wait_for("Integer.IsGreater(Container(5100).NumItems,3)", RAIL_LOAD), "Continue watching < 4 items"
    n = _rail_count(kodi, 5100)
    types = {kodi.info(f"Container(5100).ListItemAbsolute({i}).DBType")[f"Container(5100).ListItemAbsolute({i}).DBType"]
             for i in range(n)}
    assert {"movie", "episode"} <= types
    assert kodi.wait_for("Integer.IsGreater(Container(5200).NumItems,0)", RAIL_LOAD), "Next up empty"
    # the seeded show's next episode is listed (the owner's own watching may put other shows first)
    next_up = _episodes(kodi, 5200)
    assert ("Andor", "1", "3") in next_up, next_up
    # an episode in progress belongs to Continue watching only (the seeded resume points: S1E1 of each)
    continuing = set(_episodes(kodi, 5100))
    assert {(show, "1", "1") for show in RESUME_SHOWS} <= continuing, continuing
    assert not continuing & set(next_up), next_up
    assert kodi.wait_for("Integer.IsGreater(Container(5300).NumItems,0)", RAIL_LOAD)
    assert _rail_shown(kodi, 5100) and _rail_shown(kodi, 5200)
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


def _spotlight(kodi):
    """The rails whose details the spotlight shows (always exactly one)."""
    return [r for r in RAILS if kodi.cond(f"Control.IsVisible({r}1)")]


def test_spotlight_follows_the_focused_rail(kodi, library):
    """The spotlight shows the selected title of every rail, movies and TV alike, with its fanart; from
    the top bar it shows the first rail. It takes no focus: Down and Up still go rail to rail."""
    mark = kodi.log_mark()
    _home(kodi)
    assert kodi.wait_for(" + ".join(f"Integer.IsGreater(Container({r}).NumItems,0)" for r in RAILS), RAIL_LOAD)
    kodi.builtin("SetFocus(9010)")
    assert kodi.wait_for("Control.HasFocus(9010)", 3)
    assert _spotlight(kodi) == [5100]
    for rail in RAILS:
        kodi.press("Down")
        assert kodi.wait_for(f"Control.HasFocus({rail})", 3)
        assert _spotlight(kodi) == [rail]
        item = f"Container({rail}).ListItem"
        art = kodi.info(f"{item}.Art(tvshow.fanart)", f"{item}.Art(fanart)")
        assert any(art.values()), f"no fanart on {rail}"
    assert kodi.log_errors_since(mark) == []


LOGO_ART = ("tvshow.clearlogo", "tvshow.logo", "clearlogo", "logo")


def test_spotlight_details_fit_above_the_rail():
    """The parts add up to the block's height, and the block ends clear of the rail's header."""
    const = {c.get("name"): int(c.text) for c in ET.parse(XML / "Constants.xml").getroot().iter("constant")
             if re.fullmatch(r"-?\d+", c.text or "")}
    total = const["spotlight_logo_h"] + 20 + 40 + const["plot_gap"] + const["plot_h"] + 20 + const["chip_h"]
    assert const["spotlight_details_h"] == total
    assert const["spotlight_top"] >= const["edge_top"] + const["topbar_h"] + 20
    assert const["spotlight_top"] + total + 24 <= const["home_rails_top"]


def test_spotlight_shows_a_logo_or_the_title(kodi, library, switch):
    """Exactly one of the logo (55003) and the title text (55004) is drawn, whichever the item has.
    `switch` turns logos on for the test when the owner has them off."""
    _home(kodi)
    assert kodi.wait_for("Integer.IsGreater(Container(5500).NumItems,0)", RAIL_LOAD)
    total = int(kodi.info("Container(5500).NumItems")["Container(5500).NumItems"])
    first = {}  # has a logo -> (position, id) of the first item like that
    for i in range(total):
        item = f"Container(5500).ListItemAbsolute({i})"
        got = kodi.info(f"{item}.DBID", *(f"{item}.Art({a})" for a in LOGO_ART))
        dbid = got.pop(f"{item}.DBID")
        first.setdefault(any(got.values()), (i, dbid))
    for has_logo, (i, dbid) in first.items():
        kodi.builtin(f"SetFocus(5500,{i},absolute)")
        # by id: the row's order is random, and a reload shuffles it
        assert kodi.wait_for(f"Control.HasFocus(5500) + String.IsEqual(Container(5500).ListItem.DBID,{dbid})", 3), \
            "the row was reloaded during the test"
        shown, hidden = (55003, 55004) if has_logo else (55004, 55003)  # drawn a frame after the item changes
        assert kodi.wait_for(f"Control.IsVisible({shown}) + !Control.IsVisible({hidden})", 2), f"logo={has_logo}"
        time.sleep(1)
        kodi.screenshot(f"home-spotlight-{'logo' if has_logo else 'title'}")
    if len(first) < 2:
        pytest.skip(f"this library's row only has items with logo={list(first)}")


def _skip_if_owner_history_fills_rails(kodi):
    """Continue watching and Next up can only be empty if the owner's own watch history leaves them empty
    once the test seed is cleared; tests never change that history, so they skip instead."""
    own = []
    for url in ("plugin://script.embuary.helper/?info=getinprogress", "plugin://skin.swift.fusion/?info=nextup"):
        own += kodi.rpc("Files.GetDirectory", {"directory": url, "media": "video"}).get("files") or []
    if own:
        pytest.skip("the owner's own watch history fills Continue watching / Next up: " +
                    ", ".join(sorted({f["label"] for f in own})))


def test_empty_rails_hidden(kodi, library):
    library.clear()
    try:
        _skip_if_owner_history_fills_rails(kodi)
        _home(kodi)
        # an empty rail: header hidden, list disabled (draws nothing, cannot take focus)
        assert kodi.wait_for("!Control.IsVisible(5101) + !Control.IsVisible(5201)", RAIL_LOAD)
        assert not kodi.cond("Control.IsEnabled(5100)") and not kodi.cond("Control.IsEnabled(5200)")
        assert _rail_shown(kodi, 5300)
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


@pytest.mark.parametrize("pos,win,path", MORE_ITEMS)
def test_more_reaches_all(kodi, pos, win, path):
    if win == "tv":  # without a PVR add-on, Live TV offers the PVR client list (as Estuary does)
        win = 10700 if kodi.cond("System.HasPVRAddon") else 10040
    if path == ADDONS_ROOT:
        # Kodi remembers the add-on browser's last folder; More must still open its root, so that
        # Back returns to More (an earlier test or visit leaving a subfolder made this flaky)
        kodi.rpc("GUI.ActivateWindow", {"window": "addonbrowser", "parameters": ["addons://user/xbmc.gui.skin/"]})
        assert kodi.wait_for("String.StartsWith(Container.FolderPath,addons://user/)", 8)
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
    if path == ADDONS_ROOT:
        assert kodi.wait_for(f"String.IsEqual(Container.FolderPath,{ADDONS_ROOT})", 8), kodi.info("Container.FolderPath")
    kodi.press("Back")
    assert kodi.wait_for(f"Window.IsActive({MORE})", 8), (kodi.window(), kodi.info("Container.FolderPath"))
    assert kodi.log_errors_since(mark) == []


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


RAILS = (5100, 5200, 5300, 5400, 5500)
TOPBAR = "ControlGroup(9000).HasFocus | Control.HasFocus(9020)"


def _assert_focus_visible(kodi, where):
    cid = kodi.assert_focus_visible(where)
    if cid in RAILS:
        assert _rail_shown(kodi, cid), f"{where}: focus on empty rail {cid}"
    return cid


def _walk_rails(kodi):
    """Top bar -> Down through every visible rail -> Up back to the top bar, with real key presses."""
    visible = [r for r in RAILS if _rail_shown(kodi, r)]
    assert visible, "no rail visible"
    kodi.builtin("SetFocus(9010)")
    assert kodi.wait_for("Control.HasFocus(9010)", 3)
    seen = []
    for _ in visible:
        kodi.press("Down")
        seen.append(_assert_focus_visible(kodi, "down"))
    assert seen == visible, f"Down visited {seen}, visible rails {visible}"
    kodi.press("Down")  # past the last rail: stays put, still visible
    assert _assert_focus_visible(kodi, "down past last") == visible[-1]
    for expected in reversed(visible[:-1]):
        kodi.press("Up")
        assert _assert_focus_visible(kodi, "up") == expected
    kodi.press("Up")
    _assert_focus_visible(kodi, "up to top bar")
    assert kodi.cond(TOPBAR), "Up from the first visible rail did not reach the top bar"
    return visible


def test_navigation_seeded(kodi, library):
    _home(kodi)
    assert kodi.wait_for("Integer.IsGreater(Container(5100).NumItems,0) + Integer.IsGreater(Container(5200).NumItems,0)", RAIL_LOAD)
    assert _walk_rails(kodi)[:2] == [5100, 5200]


def test_navigation_empty(kodi, library):
    library.clear()
    try:
        _skip_if_owner_history_fills_rails(kodi)
        _home(kodi)
        assert kodi.wait_for("!Control.IsVisible(5101) + !Control.IsVisible(5201) + Control.IsVisible(5301)", RAIL_LOAD)
        time.sleep(1)
        assert _walk_rails(kodi)[0] == 5300
    finally:
        library.seed()


@pytest.mark.parametrize("seeded", [True, False], ids=["seeded", "empty"])
def test_focus_visible_while_rails_load(kodi, library, seeded):
    """Home opened fresh (plugin rails still loading): keys pressed at once never land on a hidden control."""
    if not seeded:
        library.clear()
    try:
        kodi.reload_skin()  # Home is kept in memory; a reload makes the plugin rails load from scratch
        _home(kodi)
        for key in ("Down", "Down", "Up", "Up", "Down"):
            kodi.press(key, wait=0.15)
            _assert_focus_visible(kodi, f"{key} while loading")
        time.sleep(3)  # loading has finished: focus must still be on something visible
        _assert_focus_visible(kodi, "after load")
    finally:
        if not seeded:
            library.seed()


@pytest.mark.parametrize("rail", [5100, 5200])
def test_plugin_tile_opens_info(kodi, library, rail):
    _home(kodi)
    assert kodi.wait_for(f"Integer.IsGreater(Container({rail}).NumItems,0)", RAIL_LOAD)
    kodi.builtin(f"SetFocus({rail})")
    assert kodi.wait_for(f"Control.HasFocus({rail})", 3)
    kodi.press("Select")
    assert kodi.wait_for("Window.IsActive(12003)", 8), f"{rail} tile did not open Info"
    kodi.press("Back")
    assert kodi.wait_for("Window.IsActive(home)", 8)
    assert kodi.window() == 10000


def test_select_info_prompt_once(kodi):
    """First Home load asks once about the recommended settings: library Select opens details
    (myvideos.selectaction=3, "Show information"; 2 would be "Resume"). Kodi's ".." items are not
    touched (owner: keep them, as other skins do). Owner-approved: the test answers Yes and leaves it set."""
    kodi.rpc("Settings.SetSettingValue", {"setting": "myvideos.selectaction", "value": 1})
    kodi.rpc("Settings.SetSettingValue", {"setting": "filelists.showparentdiritems", "value": True})
    kodi.builtin("ClearProperty(myvideos.selectaction,home)")  # first: the timer needs this value
    kodi.builtin("Skin.Reset(select_info_asked)")
    assert kodi.wait_for("!Skin.HasSetting(select_info_asked)", 3)
    kodi.builtin(f"ActivateWindow({MORE})")
    assert kodi.wait_for(f"Window.IsActive({MORE})", 8)
    kodi.rpc("GUI.ActivateWindow", {"window": "home"})  # Home's onload runs again
    assert kodi.wait_for("Window.IsActive(yesnodialog)", 10), "prompt did not appear"
    time.sleep(0.8)
    texts = kodi.info("Control.GetLabel(1)", "Control.GetLabel(9)")
    assert texts["Control.GetLabel(1)"] == "Recommended settings", texts
    kodi.screenshot("07-select-info-prompt", use_builtin=True)
    kodi.builtin(f"SetFocus({kodi.YES_BUTTON_ID})")
    assert kodi.wait_for(f"Control.HasFocus({kodi.YES_BUTTON_ID})", 3)
    kodi.press("Select")
    assert kodi.wait_for("!Window.IsActive(yesnodialog)", 5)
    end = time.time() + 5
    while kodi.rpc("Settings.GetSettingValue", {"setting": "myvideos.selectaction"})["value"] != 3:
        assert time.time() < end, "Yes did not set myvideos.selectaction to 3"
        time.sleep(0.25)
    assert kodi.rpc("Settings.GetSettingValue", {"setting": "filelists.showparentdiritems"})["value"]
    assert kodi.cond("Skin.HasSetting(select_info_asked)")
    # asked once: another Home load does not prompt
    kodi.builtin(f"ActivateWindow({MORE})")
    assert kodi.wait_for(f"Window.IsActive({MORE})", 8)
    _home(kodi)
    assert not kodi.wait_for("Window.IsActive(yesnodialog)", 4)


def test_topbar_weather_group(kodi):
    text = (ROOT / "xml" / "Includes_Fusion.xml").read_text()
    assert "Weather.IsFetched + !String.IsEmpty(Weather.Temperature)" in text
    # the icon comes from the chosen weather icon pack (built-in Lucide pack by default)
    assert "$VAR[FusionWeatherIconCurrent]" in text and "$INFO[Weather.Temperature]" in text
    _home(kodi)
    assert kodi.wait_for("Weather.IsFetched + !String.IsEmpty(Weather.Temperature)", 15)
    kodi.screenshot("p4-topbar-weather")


def test_library_tabs_switch_inside_videos(kodi):
    """Movies <-> TV shows from the top bar while the Videos window is open: Kodi ignores
    ActivateWindow for the open window, so the tab must still switch, without Home showing in between;
    Back goes Home. Then each node reopened from Home lands on itself: a switch that left Kodi's
    remembered start folder stale would resume the other node."""
    _home(kodi)
    kodi.builtin("ActivateWindow(Videos,videodb://tvshows/titles/,return)")
    assert kodi.wait_for("String.StartsWith(Container.FolderPath,videodb://tvshows/titles)", 8)
    for tab, path in ((9011, "videodb://movies/titles"), (9012, "videodb://tvshows/titles")):
        kodi.builtin(f"SetFocus({tab})")
        assert kodi.wait_for(f"Control.HasFocus({tab})", 3)
        kodi.rpc("Input.Select")
        seen = set()
        end = time.time() + 2
        while time.time() < end and not kodi.cond(f"String.StartsWith(Container.FolderPath,{path})"):
            seen.add(kodi.window())
        assert kodi.wait_for(f"String.StartsWith(Container.FolderPath,{path})", 8), f"tab {tab} did not switch"
        assert 10000 not in seen, f"tab {tab} went through Home"
    kodi.press("Back")
    assert kodi.wait_for("Window.IsActive(home)", 8)
    for tab, path in ((9011, "videodb://movies/titles"), (9012, "videodb://tvshows/titles")):
        kodi.builtin(f"SetFocus({tab})")
        assert kodi.wait_for(f"Control.HasFocus({tab})", 3)
        kodi.press("Select")
        assert kodi.wait_for(f"String.StartsWith(Container.FolderPath,{path})", 8), f"tab {tab} from Home"
        kodi.press("Back")
        assert kodi.wait_for("Window.IsActive(home)", 8)


def test_library_tab_inside_its_own_node_goes_to_the_top(kodi):
    """Deep inside TV shows (a season's episodes), the TV shows tab goes back to all TV shows; it used to
    flash Home and reopen the same season (Kodi resumes a node opened with "return" at its start folder).
    Back from there goes Home."""
    _home(kodi)
    shows = "videodb://tvshows/titles/"
    show = kodi.rpc("VideoLibrary.GetTVShows", {"limits": {"start": 0, "end": 1}})["tvshows"][0]["tvshowid"]
    kodi.builtin(f"ActivateWindow(Videos,{shows},return)")
    assert kodi.wait_for("Container.Content(tvshows)", 8)
    kodi.builtin(f"Container.Update({shows}{show}/1/)")
    assert kodi.wait_for("Container.Content(episodes)", 8)
    kodi.builtin("SetFocus(9012)")
    assert kodi.wait_for("Control.HasFocus(9012)", 3)
    kodi.press("Select")
    assert kodi.wait_for(f"Container.Content(tvshows) + String.IsEqual(Container.FolderPath,{shows})", 8), \
        kodi.info("Container.FolderPath")
    assert kodi.window() == 10025
    kodi.press("Back")
    assert kodi.wait_for("Window.IsActive(home)", 8)


def test_settings_window_fusion_cards(kodi):
    """Settings is styled like More: Fusion top bar, two card panels (System 6000, Settings 6001) sharing
    FusionMenuCardLayouts; Down keeps the column, Up from the top row reaches the top bar."""
    text = (ROOT / "xml" / "Settings.xml").read_text()
    assert text.count('<include content="FusionMenuCardLayouts">') == 2
    assert '<include content="FusionTopBar">' in text
    more = (ROOT / "xml" / "Custom_1120_More.xml").read_text()
    assert '<include content="FusionMenuCardLayouts">' in more
    _home(kodi)
    kodi.rpc("GUI.ActivateWindow", {"window": "settings"})
    assert kodi.wait_for("Window.IsActive(settings) + Control.HasFocus(6000)", 5)
    # keys, not SetFocus: the helper runs builtins async, and the panel keeps its position between visits
    time.sleep(0.5)  # Kodi drops key presses during the window's open animation
    # step from wherever the panel was left (it keeps its position; Left at the edge wraps, as Kodi's panels do)
    position = int(kodi.info("Container(6000).Position")["Container(6000).Position"])
    kodi.press(*(["Right"] * (2 - position) if position < 2 else ["Left"] * (position - 2)))
    assert kodi.wait_for("Integer.IsEqual(Container(6000).Position,2)", 3)
    kodi.press("Down")
    assert kodi.wait_for("Control.HasFocus(6001) + Integer.IsEqual(Container(6001).Position,2)", 3), kodi.focused()
    kodi.press("Up")
    assert kodi.wait_for("Control.HasFocus(6000)", 3)
    kodi.press("Up")
    assert kodi.wait_for("ControlGroup(9000).HasFocus()", 3), kodi.focused()
    kodi.screenshot("p4-settings")


FAVOURITE_ROWS = {"movie": 7100, "tvshow": 7200, "episode": 7300, "other": 7400}


def test_favourites_rows_by_kind(kodi):
    """Favourites (More > Favourites, or Kodi's own Favourites window) lists every favourite once, in the row
    of its kind: library movies and shows as posters, episodes as stills, the rest as cards. Rows without
    items hide; focus starts on the first shown row."""
    favourites = kodi.rpc("Favourites.GetFavourites").get("favourites") or []
    if not favourites:
        pytest.skip("no favourites")
    _home(kodi)
    kodi.builtin("ActivateWindow(FavouritesBrowser)")  # Kodi's window hands over to the skin's
    assert kodi.wait_for("Window.IsActive(1122)", 8)
    assert kodi.wait_for(" | ".join(f"Control.HasFocus({row})" for row in FAVOURITE_ROWS.values()), 10), kodi.focused()
    counts = {}
    for kind, row in FAVOURITE_ROWS.items():
        prop = f"Window(home).Property(fusion_fav_{kind})"
        counts[kind] = int(kodi.info(prop)[prop] or 0)
        if counts[kind]:
            assert kodi.wait_for(f"Integer.IsEqual(Container({row}).NumItems,{counts[kind]})", 10), kind
        else:  # its row group hides (Kodi's Control.IsVisible ignores a hidden parent: check the items)
            assert not kodi.cond(f"Integer.IsGreater(Container({row}).NumItems,0)"), kind
    assert sum(counts.values()) == len(favourites), counts
    for kind in ("movie", "episode"):  # library items keep their library identity (art, info page)
        if counts[kind]:
            key = f"Container({FAVOURITE_ROWS[kind]}).ListItem(0).DBType"
            assert kodi.info(key)[key] == kind
    kodi.screenshot("p4-favourites")


# ---------- skin settings: the Home screen page ----------

ROW_SWITCH = {5100: "home_no_inprogress", 5200: "home_no_nextup", 5300: "home_no_recent_movies",
              5400: "home_no_recent_episodes", 5500: "home_no_unwatched"}
SWITCHES = ["home_no_logo", "home_no_badges", "home_no_plot_scroll", *ROW_SWITCH.values()]


@pytest.fixture
def switch(kodi):
    """switch(name, off): sets a Home switch; every switch is put back as it was afterwards."""
    def put(name, off):
        kodi.builtin(f"Skin.SetBool({name})" if off else f"Skin.Reset({name})")
        assert kodi.wait_for(f"{'' if off else '!'}Skin.HasSetting({name})", 5), name

    before = {n: kodi.cond(f"Skin.HasSetting({n})") for n in SWITCHES}
    for n, off in before.items():
        if off:
            put(n, False)
    yield put
    for n, off in before.items():
        if kodi.cond(f"Skin.HasSetting({n})") != off:
            put(n, off)


def _rows_loaded(kodi, rows):
    _home(kodi)
    assert kodi.wait_for(" + ".join(f"Control.IsVisible({r + 1})" for r in rows), RAIL_LOAD)
    time.sleep(0.5)


def test_settings_page_offers_only_switches_home_reads():
    page = ET.parse(XML / "SkinSettings.xml").getroot().find(".//control[@id='610']")
    keys = [re.search(r"\((\w+)\)", c.findtext("onclick")).group(1) for c in page.findall("control")]
    assert keys == SWITCHES
    home = (XML / "Home.xml").read_text() + (XML / "Includes_Fusion.xml").read_text()
    assert all(f"Skin.HasSetting({k})" in home for k in keys)


@pytest.mark.parametrize("off", [(5100,), (5200,), (5300,), (5400,), (5500,), (5100, 5200, 5400)], ids=str)
def test_rows_switched_off(kodi, library, switch, off):
    """A row that is off is gone: Down and Up pass it, and the first row left is the spotlight's."""
    mark = kodi.log_mark()
    for row in off:
        switch(ROW_SWITCH[row], True)
    left = [r for r in RAILS if r not in off]
    _rows_loaded(kodi, left)
    assert not any(kodi.cond(f"Control.IsVisible({r + 1})") for r in off)
    assert _walk_rails(kodi) == left
    assert _spotlight(kodi) == left[:1]  # focus is back on the top bar
    kodi.screenshot(f"home-rows-off-{'-'.join(map(str, off))}")
    assert kodi.log_errors_since(mark) == []


def test_all_rows_switched_off(kodi, library, switch):
    """Nothing to show: focus stays on the top bar and the tabs still work."""
    for key in ROW_SWITCH.values():
        switch(key, True)
    kodi.rpc("GUI.ActivateWindow", {"window": "settings"})
    assert kodi.wait_for("Window.IsActive(settings)", 8)
    _home(kodi)
    time.sleep(1)
    assert kodi.cond(TOPBAR), kodi.focused()
    kodi.press("Down")
    assert kodi.cond(TOPBAR), kodi.focused()
    assert _spotlight(kodi) == []
    switch(ROW_SWITCH[5300], False)  # back on: the row returns without a restart
    _rows_loaded(kodi, [5300])


def test_logo_and_badges_switched_off(kodi, library, switch):
    _rows_loaded(kodi, [5500])
    total = int(kodi.info("Container(5500).NumItems")["Container(5500).NumItems"])
    logo = next((i for i in range(total) if any(kodi.info(
        *(f"Container(5500).ListItemAbsolute({i}).Art({a})" for a in LOGO_ART)).values())), None)
    if logo is None:
        pytest.skip("no unwatched movie with a logo")
    kodi.builtin(f"SetFocus(5500,{logo},absolute)")
    assert kodi.wait_for("Control.HasFocus(5500) + Control.IsVisible(55003) + Control.IsVisible(55005)", 3)
    switch("home_no_logo", True)
    assert kodi.wait_for("!Control.IsVisible(55003) + Control.IsVisible(55004)", 3)
    switch("home_no_badges", True)
    assert kodi.wait_for("!Control.IsVisible(55005)", 3)
    time.sleep(0.5)
    kodi.screenshot("home-plain-text")


def test_long_plot_scrolls_unless_switched_off(kodi, library, switch):
    """A plot just over three lines reaches its last line by itself; switched off, it stays put."""
    _rows_loaded(kodi, [5300])
    total = int(kodi.info("Container(5300).NumItems")["Container(5300).NumItems"])
    plots = [kodi.info(k)[k] for k in (f"Container(5300).ListItemAbsolute({i}).Plot" for i in range(total))]
    rows = [i for i, x in enumerate(plots) if 240 <= len(x) <= 320]
    if not rows:
        pytest.skip("no recent movie with a plot of four or five lines")

    def show():
        kodi.builtin("SetFocus(9010)")
        assert kodi.wait_for("Control.HasFocus(9010)", 3)
        kodi.builtin(f"SetFocus(5300,{rows[0]},absolute)")
        assert kodi.wait_for("Control.HasFocus(5300) + Container(53002).HasNext", 3)

    switch("home_no_plot_scroll", True)
    show()
    assert not kodi.wait_for("!Container(53002).HasNext", 10), "scrolled although switched off"
    switch("home_no_plot_scroll", False)
    assert kodi.wait_for("!Container(53002).HasNext", 14), "never reached the end"
