import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "tools"))

import pytest

import lint

ROOT = Path(__file__).resolve().parent.parent
MOVIES = "videodb://movies/titles/"
SHOWS = "videodb://tvshows/titles/"
GENRES = "videodb://movies/genres/"
EMPTY = "videodb://musicvideos/titles/"  # this library has no music videos
VIEWS = tuple(range(50, 58))  # 54-57: tests/test_views.py
LIBRARY_FILES = {"MyVideoNav.xml", "View_50_RowList.xml", "View_51_PosterGrid.xml",
                 "View_52_LandscapeGrid.xml", "View_53_EpisodeList.xml"}
SELECT_INFO = 3  # myvideos.selectaction "Show information" (2 is "Resume"); owner-approved, left set


@pytest.fixture
def select_opens_info(kodi):
    """Library Select runs Kodi's myvideos.selectaction (skin onclicks are ignored by media-window
    views); the skin's one-time Home prompt sets it to Show information."""
    kodi.rpc("Settings.SetSettingValue", {"setting": "myvideos.selectaction", "value": SELECT_INFO})


@pytest.fixture(autouse=True)
def back_home(kodi):
    yield
    if kodi.cond("Player.HasMedia"):
        kodi.rpc("Player.Stop", {"playerid": 1})
    kodi.rpc("GUI.ActivateWindow", {"window": "home"})
    kodi.wait_for("Window.IsActive(home)", 8)


def _open(kodi, path, content=None):
    kodi.rpc("GUI.ActivateWindow", {"window": "videos", "parameters": [path, "return"]})
    # StartsWith: Kodi may rewrite the path (a flattened one-season show opens its season)
    assert kodi.wait_for(f"Window.IsActive(10025) + String.StartsWith(Container.FolderPath,{path})", 10), \
        kodi.info("Container.FolderPath")
    if content:
        assert kodi.wait_for(f"Container.Content({content})", 5), kodi.info("Container.Content")
    time.sleep(0.5)


def _view(kodi):
    """The id of the one visible library view."""
    shown = [v for v in VIEWS if kodi.cond(f"Control.IsVisible({v})")]
    assert len(shown) == 1, f"visible views {shown}"
    return shown[0]


def _set_view(kodi, view):
    kodi.builtin(f"Container.SetViewMode({view})")
    assert kodi.wait_for(f"Control.IsVisible({view})", 5), f"view {view} not shown"


def _columns(kodi, view):
    """Columns of a panel: the first absolute index whose tile sits in column 0 again."""
    for i in range(1, 12):
        kodi.builtin(f"SetFocus({view},{i},absolute)")
        time.sleep(0.4)  # the helper runs builtins asynchronously
        if kodi.info(f"Container({view}).Column")[f"Container({view}).Column"] == "0":
            return i
    raise AssertionError("no wrap within 12 items")


def _first_movie(kodi):
    """Focus the first movie tile (past a ".." item) and return its id."""
    _open(kodi, MOVIES, "movies")
    kodi.builtin("SetFocus(51,0,absolute)")
    assert kodi.wait_for("Control.HasFocus(51) + Integer.IsEqual(Container(51).Position,0)", 3)
    if kodi.cond("Container(51).ListItem.IsParentFolder"):
        kodi.press("Right")
    return int(kodi.info("Container(51).ListItem.DBID")["Container(51).ListItem.DBID"])


def _show(kodi, match):
    """The first show whose list of season numbers satisfies `match`."""
    for show in kodi.rpc("VideoLibrary.GetTVShows")["tvshows"]:
        got = kodi.rpc("VideoLibrary.GetSeasons", {"tvshowid": show["tvshowid"], "properties": ["season"]})
        if match(sorted(x["season"] for x in got.get("seasons", []))):
            return show["tvshowid"]
    pytest.skip("no matching show in this library")


def test_library_views_pass_strict_lint():
    listed = {l.strip() for l in (ROOT / "tools" / "bespoke.txt").read_text().splitlines()}
    assert LIBRARY_FILES <= listed
    assert lint.run(ROOT, listed) == []


def test_movies_default_view(kodi, library):
    mark = kodi.log_mark()
    _open(kodi, MOVIES, "movies")
    assert _view(kodi) == 51
    assert kodi.info("Container.ViewMode")["Container.ViewMode"] == "Poster grid"
    assert _columns(kodi, 51) == 7
    assert kodi.wait_for("Control.HasFocus(51)", 3)
    header = kodi.info("Control.GetLabel(9101)", "Control.GetLabel(9102)")
    assert header["Control.GetLabel(9101)"] == "Movies"
    assert header["Control.GetLabel(9102)"].startswith(kodi.info("Container.NumItems")["Container.NumItems"])
    time.sleep(1.5)  # artwork
    kodi.screenshot("07-movies-poster-grid")
    kodi.press("Right")
    time.sleep(0.6)
    assert kodi.log_errors_since(mark) == []


def test_shows_default_view(kodi):
    mark = kodi.log_mark()
    _open(kodi, SHOWS, "tvshows")
    assert _view(kodi) == 51
    assert kodi.info("Control.GetLabel(9101)")["Control.GetLabel(9101)"] == "TV shows"
    time.sleep(1.5)
    kodi.screenshot("07-shows-poster-grid")
    assert kodi.log_errors_since(mark) == []


def test_landscape_grid(kodi):
    _open(kodi, SHOWS, "tvshows")
    original = _view(kodi)
    try:
        _set_view(kodi, 52)
        assert kodi.info("Container.ViewMode")["Container.ViewMode"] == "Landscape grid"
        assert _columns(kodi, 52) == 4
        kodi.builtin("SetFocus(52,0,absolute)")  # row 0, column 0
        assert kodi.wait_for("Container(52).Row(0) + Container(52).Column(0)", 3)
        row = "0"
        for _ in range(3):
            kodi.press("Right")
            time.sleep(0.4)
        assert kodi.info("Container(52).Row")["Container(52).Row"] == row
        assert kodi.info("Container(52).Column")["Container(52).Column"] == "3"
        kodi.builtin("SetFocus(52,1,absolute)")
        time.sleep(1.5)
        kodi.screenshot("p5-landscape-4up")
    finally:
        _set_view(kodi, original)


def test_movie_select_opens_info(kodi, select_opens_info):
    mid = _first_movie(kodi)
    props = ["playcount", "lastplayed", "resume"]
    before = kodi.rpc("VideoLibrary.GetMovieDetails", {"movieid": mid, "properties": props})["moviedetails"]
    try:
        kodi.builtin("SetFocus(51)")
        assert kodi.wait_for("Control.HasFocus(51)", 3)
        kodi.press("Select")
        assert kodi.wait_for("Window.IsActive(12003)", 8)
        time.sleep(1)
        assert not kodi.cond("Player.HasVideo")
        kodi.press("Back")
        assert kodi.wait_for("!Window.IsActive(12003) + Window.IsActive(10025)", 5)
    finally:
        if kodi.cond("Player.HasMedia"):
            kodi.rpc("Player.Stop", {"playerid": 1})
            kodi.wait_for("!Player.HasMedia", 5)
        kodi.rpc("VideoLibrary.SetMovieDetails", {"movieid": mid, **{p: before[p] for p in props}})


def test_show_select_opens_seasons(kodi, select_opens_info):
    """Kodi behaviour: Select on a show is folder navigation (selectaction does not apply); Info on
    a show comes from the Info key, and Back returns to the shows."""
    _open(kodi, SHOWS, "tvshows")
    assert kodi.wait_for("Control.HasFocus(51) + !Container(51).ListItem.IsParentFolder", 3)
    kodi.press("Select")
    assert kodi.wait_for("Container.Content(seasons) | Container.Content(episodes)", 8)
    kodi.press("Back")
    assert kodi.wait_for("Container.Content(tvshows)", 8)


@pytest.fixture
def parent_items_on(kodi):
    """A user who declined the recommended settings still sees Kodi's ".."; restored afterwards."""
    key = {"setting": "filelists.showparentdiritems"}
    was = kodi.rpc("Settings.GetSettingValue", key)["value"]
    kodi.rpc("Settings.SetSettingValue", {**key, "value": True})
    yield
    kodi.rpc("Settings.SetSettingValue", {**key, "value": was})


def test_parent_item_skipped_and_back_goes_up(kodi, parent_items_on):
    """Kodi's ".." is a small back button, not the default focus; Back still goes up a level.
    Kodi remembers the last focused item per folder (and keeps Videos in a subfolder of the path it
    is asked for), so the test starts from the shows list, makes a real item the remembered one,
    and leaves it that way: repeated runs stay independent."""
    _shows_root(kodi)
    kodi.press("Select")  # into the show (seasons, or episodes for a flattened one-season show)
    assert kodi.wait_for("Container.Content(seasons) | Container.Content(episodes)", 8)
    view = kodi.assert_focus_visible("in show")
    kodi.builtin(f"SetFocus({view},1,absolute)")  # forget a ".." an earlier run may have left focused
    assert kodi.wait_for("!ListItem.IsParentFolder", 3)
    kodi.press("Back")
    assert kodi.wait_for("Container.Content(tvshows)", 8)
    kodi.press("Select")
    assert kodi.wait_for("Container.Content(seasons) | Container.Content(episodes)", 8)
    view = kodi.assert_focus_visible("in show again")
    assert kodi.wait_for("!ListItem.IsParentFolder", 3), "opened on the .. item"
    kodi.builtin(f"SetFocus({view},0,absolute)")  # still reachable, and focus stays on it
    assert kodi.wait_for("ListItem.IsParentFolder", 3)
    time.sleep(0.6)
    assert kodi.cond("ListItem.IsParentFolder")
    kodi.screenshot("p5-parent-item-on")
    kodi.builtin(f"SetFocus({view},1,absolute)")  # leave a real item remembered for the next run
    assert kodi.wait_for("!ListItem.IsParentFolder", 3)
    kodi.press("Back")
    assert kodi.wait_for("Container.Content(tvshows)", 8)


def _shows_root(kodi):
    """The TV shows list with a show focused, even if Videos was left inside a show."""
    kodi.rpc("GUI.ActivateWindow", {"window": "videos", "parameters": [SHOWS, "return"]})
    assert kodi.wait_for("Window.IsActive(10025)", 10)
    for _ in range(3):
        if kodi.wait_for("Container.Content(tvshows)", 2):
            break
        kodi.action("parentdir")
    assert kodi.wait_for("Container.Content(tvshows)", 5), kodi.info("Container.FolderPath")
    kodi.builtin("SetFocus(51)")
    assert kodi.wait_for("Control.HasFocus(51)", 3)
    if kodi.cond("Container(51).ListItem.IsParentFolder"):
        kodi.builtin("SetFocus(51,1,absolute)")
    assert kodi.wait_for("Control.HasFocus(51) + !Container(51).ListItem.IsParentFolder", 3)


def test_episode_list_view(kodi):
    mark = kodi.log_mark()
    sid = _show(kodi, lambda seasons: len([n for n in seasons if n > 0]) >= 2)
    _open(kodi, f"{SHOWS}{sid}/", "seasons")
    assert _view(kodi) == 51
    time.sleep(1)
    kodi.screenshot("07-seasons-poster-grid")
    # Select on a season opens its episodes (seasons keep Kodi's default select)
    kodi.builtin(f"SetFocus(51,{_season_position(kodi, 1)},absolute)")
    assert kodi.wait_for("String.IsEqual(Container(51).ListItem.Season,1)", 3)
    kodi.press("Select")
    assert kodi.wait_for("Container.Content(episodes)", 8)
    assert kodi.wait_for("Control.IsVisible(53)", 3)
    assert _view(kodi) == 53
    assert kodi.info("Container.ViewMode")["Container.ViewMode"] == "Episodes"
    time.sleep(1.5)
    # ".." is listed (owner's choice) at the top, but the folder opens on its first episode
    assert kodi.wait_for("Control.HasFocus(53) + !ListItem.IsParentFolder", 3)
    kodi.builtin("SetFocus(53,0,absolute)")
    assert kodi.wait_for("Container(53).Row(0) + ListItem.IsParentFolder", 3)
    time.sleep(1)
    kodi.screenshot("p5-episode-list")
    kodi.press("Back")
    assert kodi.wait_for("Container.Content(seasons)", 8)
    assert kodi.log_errors_since(mark) == []


def _season_position(kodi, season):
    n = int(kodi.info("Container(51).NumItems")["Container(51).NumItems"] or 0)
    for i in range(n + 2):  # NumItems leaves out "..", the absolute index does not
        key = f"Container(51).ListItemAbsolute({i}).Season"
        if kodi.info(key)[key] == str(season):
            return i
    raise AssertionError(f"season {season} not listed")


def test_specials_season(kodi):
    sid = _show(kodi, lambda seasons: 0 in seasons)
    _open(kodi, f"{SHOWS}{sid}/0/", "episodes")
    assert _view(kodi) == 53
    assert int(kodi.info("Container.NumItems")["Container.NumItems"]) > 0


def test_single_season_show(kodi):
    """Kodi's flatten setting decides whether a one-season show lists seasons or episodes; both render."""
    sid = _show(kodi, lambda seasons: seasons == [1])
    _open(kodi, f"{SHOWS}{sid}/")
    assert kodi.wait_for("Container.Content(episodes) | Container.Content(seasons)", 5)
    expected = 53 if kodi.cond("Container.Content(episodes)") else 51
    assert _view(kodi) == expected


def test_list_view_for_genres(kodi):
    mark = kodi.log_mark()
    _open(kodi, GENRES, "genres")
    assert _view(kodi) == 50  # the only view offered for genres
    for grid in (51, 52, 53):
        assert not kodi.cond(f"Control.IsVisible({grid})")
    kodi.builtin("SetFocus(50,2,absolute)")
    time.sleep(1)
    kodi.screenshot("07-list-genres")
    assert kodi.log_errors_since(mark) == []


def test_list_view_for_movies(kodi):
    _open(kodi, MOVIES, "movies")
    original = _view(kodi)
    try:
        _set_view(kodi, 50)
        kodi.builtin("SetFocus(50)")
        assert kodi.wait_for("Control.HasFocus(50)", 3)
        time.sleep(1.5)
        kodi.screenshot("07-list-movies")
    finally:
        _set_view(kodi, original)


def test_view_switch_persists(kodi):
    _open(kodi, MOVIES, "movies")
    original = _view(kodi)
    try:
        _set_view(kodi, 50)
        kodi.rpc("GUI.ActivateWindow", {"window": "home"})
        assert kodi.wait_for("Window.IsActive(home)", 8)
        _open(kodi, MOVIES, "movies")
        assert _view(kodi) == 50
    finally:
        _set_view(kodi, original)
    assert _view(kodi) == original


def test_missing_art_fallback(kodi):
    mid = _first_movie(kodi)
    before = kodi.rpc("VideoLibrary.GetMovieDetails", {"movieid": mid, "properties": ["art", "title"]})["moviedetails"]
    long_title = "A Very Long Movie Title That Keeps Going Well Past Sixty Characters To Test"
    try:
        kodi.rpc("VideoLibrary.SetMovieDetails", {"movieid": mid, "art": {"poster": None}, "title": long_title})
        kodi.rpc("GUI.ActivateWindow", {"window": "home"})
        _open(kodi, MOVIES, "movies")
        assert kodi.info("Container(51).ListItem.DBID")["Container(51).ListItem.DBID"] == str(mid)
        assert kodi.info("Container(51).ListItem.Art(poster)")["Container(51).ListItem.Art(poster)"] == ""
        kodi.press("Right")  # the fallback card unfocused, its neighbour focused
        time.sleep(1.5)
        kodi.screenshot("07-missing-art")
    finally:
        kodi.rpc("VideoLibrary.SetMovieDetails", {
            "movieid": mid, "art": {"poster": before["art"].get("poster")}, "title": before["title"]})
    after = kodi.rpc("VideoLibrary.GetMovieDetails", {"movieid": mid, "properties": ["art", "title"]})["moviedetails"]
    assert after["art"].get("poster") == before["art"].get("poster") and after["title"] == before["title"]


def test_empty_library_shows_message(kodi):
    _open(kodi, EMPTY)
    assert kodi.wait_for("Control.IsVisible(9103)", 5), "empty message not shown"
    kodi.assert_focus_visible("empty view")
    kodi.press("Down")
    kodi.assert_focus_visible("down on empty view")
    time.sleep(0.5)
    kodi.screenshot("07-empty")


@pytest.mark.parametrize("path,content", [(MOVIES, "movies"), (GENRES, "genres")])
def test_library_navigation(kodi, path, content):
    """View -> Up -> header buttons -> Up -> top bar -> Down -> view, focus always visible; Back leaves."""
    _open(kodi, path, content)
    view = kodi.assert_focus_visible("open")
    assert view in VIEWS
    kodi.builtin(f"SetFocus({view},0,absolute)")  # Kodi restores the last focused item; start at the top
    assert kodi.wait_for(f"Integer.IsEqual(Container({view}).Position,0)", 3)
    kodi.press("Up")
    assert kodi.assert_focus_visible("up to header") in (2, 3)
    kodi.press("Up")
    kodi.assert_focus_visible("up to top bar")
    assert kodi.cond("ControlGroup(9000).HasFocus | Control.HasFocus(9020)")
    kodi.press("Down")
    assert kodi.assert_focus_visible("down to view") == view
    kodi.press("Back")  # opened with "return": Back leaves the library for where we came from
    assert kodi.wait_for("Window.IsActive(home)", 8)


def _header_chips(kodi):
    """Walk the header row (9050) to the right from Sort; returns the (id, label) of each chip met."""
    kodi.builtin("SetFocus(3)")
    assert kodi.wait_for("Control.HasFocus(3)", 3)
    seen = [kodi.focused()]
    for _ in range(3):  # one press past the last chip: focus stays put
        kodi.press("Right", wait=0.8)
        if kodi.focused() not in seen:
            seen.append(kodi.focused())
    return seen


@pytest.mark.parametrize("path", [MOVIES, SHOWS])
def test_update_library_chip(kodi, path):
    """Update library is the last header chip (Up from the list lands on Sort, never on a scan),
    focus reaches it, and it shows Kodi's own label. Not clicked: a scan would change the library."""
    _open(kodi, path)
    chips = _header_chips(kodi)
    assert [c[0] for c in chips] == [3, 2, 9060], chips
    assert kodi.cond("String.IsEqual(Control.GetLabel(9060),$LOCALIZE[653])")


def test_update_library_chip_only_in_the_library(kodi):
    kodi.rpc("GUI.ActivateWindow", {"window": "videos", "parameters": ["sources://video/", "return"]})
    assert kodi.wait_for("Window.IsActive(videos) + !Container.IsUpdating", 10)
    time.sleep(0.5)
    assert not kodi.cond("Control.IsVisible(9060)")
