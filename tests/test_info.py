"""Info dialog (DialogVideoInfo, 12003): movie, show, season and episode pages."""
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "tools"))

import pytest

import lint
from conftest import MOVIE_PROPS, Restore, assert_menu_centred

ROOT = Path(__file__).resolve().parent.parent
INFO = 12003
MOVIES = "videodb://movies/titles/"
SHOWS = "videodb://tvshows/titles/"
VIEWS = (50, 51, 52, 53)
RAIL_LOAD = 20
PRIMARY, PLAY, RESUME, FROM_START, FAVOURITE, TRAILER, WATCHED, MORE = 400, 8, 9, 401, 402, 11, 403, 404
CAST, RAIL = 50, 5000


@pytest.fixture(autouse=True)
def back_home(kodi):
    yield
    for _ in range(3):  # context menu, Info, ...
        if not kodi.cond("System.HasActiveModalDialog"):
            break
        kodi.action("back")
        time.sleep(0.4)
    if kodi.cond("Player.HasMedia"):
        kodi.rpc("Player.Stop", {"playerid": 1})
    kodi.rpc("GUI.ActivateWindow", {"window": "home"})
    kodi.wait_for("Window.IsActive(home)", 8)


def _label(kodi, name):
    return kodi.info(name)[name]


def _movie(kodi, offset=0):
    """An unwatched, not started movie (title order), skipping `offset` matches."""
    got = kodi.rpc("VideoLibrary.GetMovies", {
        "properties": MOVIE_PROPS, "sort": {"method": "title"},
        "filter": {"and": [{"field": "playcount", "operator": "is", "value": "0"},
                           {"field": "inprogress", "operator": "false", "value": ""}]},
        "limits": {"start": offset, "end": offset + 1}})
    return got["movies"][0]


def _open_library(kodi, path, content):
    kodi.rpc("GUI.ActivateWindow", {"window": "videos", "parameters": [path, "return"]})
    assert kodi.wait_for(f"Window.IsActive(10025) + String.StartsWith(Container.FolderPath,{path})", 10)
    assert kodi.wait_for(f"Container.Content({content})", 5), kodi.info("Container.Content")
    time.sleep(0.5)
    views = [v for v in VIEWS if kodi.cond(f"Control.IsVisible({v})")]
    assert len(views) == 1, views
    return views[0]


def _focus_item(kodi, view, field, value):
    """Focus the library item whose ListItem.<field> equals value (one batched lookup)."""
    n = int(_label(kodi, "Container.NumItems") or 0) + 2  # NumItems leaves out ".." / "All seasons"
    keys = [f"Container({view}).ListItemAbsolute({i}).{field}" for i in range(n)]
    got = kodi.info(*keys)
    pos = next((i for i, k in enumerate(keys) if got[k] == str(value)), None)
    assert pos is not None, f"{field}={value} not listed"
    kodi.builtin(f"SetFocus({view},{pos},absolute)")
    assert kodi.wait_for(f"Control.HasFocus({view}) + String.IsEqual(Container({view}).ListItem.{field},{value})", 3)


def _info(kodi):
    kodi.press("Info")
    assert kodi.wait_for(f"Window.IsActive({INFO})", 8), "Info did not open"
    assert kodi.wait_for(f"!String.IsEmpty(Window({INFO}).Property(Watched))", 5), "info script did not run"
    assert kodi.wait_for(f"Control.HasFocus({PRIMARY})", 3), "dialog did not open on the primary button"
    # Opened by the Info key from the library, Kodi reports no focused control until the first key
    # (Estuary's dialog does the same), and that key only restores focus. Settle it explicitly.
    kodi.builtin(f"SetFocus({PRIMARY})")
    assert kodi.wait_for(f"Control.HasFocus({PRIMARY})", 3)
    time.sleep(0.4)


def _movie_info(kodi, movieid):
    view = _open_library(kodi, MOVIES, "movies")
    _focus_item(kodi, view, "DBID", movieid)
    _info(kodi)
    assert _label(kodi, "ListItem.DBID") == str(movieid)


def _show_info(kodi, showid):
    view = _open_library(kodi, SHOWS, "tvshows")
    _focus_item(kodi, view, "DBID", showid)
    _info(kodi)


def _season_info(kodi, showid, season):
    view = _open_library(kodi, f"{SHOWS}{showid}/", "seasons")
    _focus_item(kodi, view, "Season", season)
    _info(kodi)


def _episode_info(kodi, showid, season, episodeid):
    view = _open_library(kodi, f"{SHOWS}{showid}/{season}/", "episodes")
    _focus_item(kodi, view, "DBID", episodeid)
    _info(kodi)


def _show_with(kodi, match):
    for show in kodi.rpc("VideoLibrary.GetTVShows")["tvshows"]:
        got = kodi.rpc("VideoLibrary.GetSeasons", {"tvshowid": show["tvshowid"], "properties": ["season"]})
        seasons = sorted(x["season"] for x in got.get("seasons") or [])
        if match(seasons):
            return show["tvshowid"], seasons
    pytest.skip("no matching show in this library")


def _rail_count(kodi, rail):
    return int(_label(kodi, f"Container({rail}).NumItems") or 0)


def test_info_passes_strict_lint():
    listed = {l.strip() for l in (ROOT / "tools" / "bespoke.txt").read_text().splitlines()}
    assert "DialogVideoInfo.xml" in listed
    assert lint.run(ROOT, listed) == []


def test_kodi_control_ids_kept(kodi):
    """Kodi drives these ids from C++ (GUIDialogVideoInfo.cpp), as in Estuary; a control that is
    missing from the window never reports enabled. 9 (resume) is checked by the resume test."""
    _movie_info(kodi, _movie(kodi)["movieid"])
    missing = [cid for cid in (PLAY, 6, 7, 10, 11, 13, 14, 15, CAST, RAIL) if not kodi.cond(f"Control.IsEnabled({cid})")]
    assert missing == []


def test_movie_info_play_button(kodi):
    mark = kodi.log_mark()
    movie = _movie(kodi)
    _movie_info(kodi, movie["movieid"])
    cid, label = kodi.focused()
    assert cid == PRIMARY and label == "Play", (cid, label)
    kodi.assert_focus_visible("movie info")
    assert kodi.cond(f"Control.IsEnabled({PLAY}) + !Control.IsEnabled({RESUME})")  # Kodi's own buttons
    assert kodi.wait_for(f"Integer.IsGreater(Container({CAST}).NumItems,0)", 3)
    time.sleep(1.5)  # artwork
    kodi.screenshot("08-movie")
    assert kodi.log_errors_since(mark) == []


def test_movie_info_resume_button(kodi):
    movie = _movie(kodi, 1)
    restore = Restore(kodi, movie["movieid"])
    try:
        kodi.rpc("VideoLibrary.SetMovieDetails", {"movieid": movie["movieid"], "resume": {"position": 600, "total": 3600}})
        _movie_info(kodi, movie["movieid"])
        assert kodi.wait_for(f"Control.HasFocus({PRIMARY})", 3)
        assert kodi.cond(f"Control.IsEnabled({RESUME})")  # Kodi saw the resume point
        assert kodi.wait_for(f"String.IsEqual(Control.GetLabel({PRIMARY}),Resume at 10 min)", 3), kodi.focused()
        assert kodi.cond(f"Control.IsVisible({FROM_START})")
        assert _label(kodi, f"Window({INFO}).Property(MinutesLeft)") == "50"
        kodi.assert_focus_visible("resume")
        time.sleep(1.5)
        kodi.screenshot("08-movie-resume")
    finally:
        kodi.action("back")
        restore()


def test_watched_toggle(kodi):
    movie = _movie(kodi, 2)
    restore = Restore(kodi, movie["movieid"])
    try:
        _movie_info(kodi, movie["movieid"])
        kodi.builtin(f"SetFocus({WATCHED})")
        assert kodi.wait_for(f"Control.HasFocus({WATCHED})", 3)
        kodi.press("Select")
        assert kodi.wait_for(f"String.IsEqual(Window({INFO}).Property(Watched),1)", 5)
        got = kodi.rpc("VideoLibrary.GetMovieDetails", {"movieid": movie["movieid"], "properties": ["playcount"]})
        assert got["moviedetails"]["playcount"] == 1
        kodi.press("Select")
        assert kodi.wait_for(f"String.IsEqual(Window({INFO}).Property(Watched),0)", 5)
        kodi.assert_focus_visible("after toggles")
    finally:
        restore()


def test_more_button_opens_context(kodi):
    _movie_info(kodi, _movie(kodi)["movieid"])
    kodi.builtin(f"SetFocus({MORE})")
    assert kodi.wait_for(f"Control.HasFocus({MORE})", 3)
    kodi.press("Select")
    assert kodi.wait_for("Window.IsActive(contextmenu)", 5), "⋯ did not open Kodi's context menu"
    time.sleep(0.8)
    # a real Kodi context menu: no Cancel button, panel centred on the screen
    assert not kodi.cond("Control.IsVisible(1000)"), "template button visible"
    shot = kodi.screenshot("p3-more-menu", use_builtin=True)
    assert_menu_centred(shot)
    kodi.press("Back")
    assert kodi.wait_for(f"!Window.IsActive(contextmenu) + Window.IsActive({INFO})", 5)
    kodi.assert_focus_visible("after menu")


def test_long_title_truncates(kodi):
    movie = _movie(kodi)
    restore = Restore(kodi, movie["movieid"])
    title = "An Extremely Long Movie Title That Goes On And On Well Past Eighty Characters Total"
    assert len(title) >= 80
    try:
        kodi.rpc("VideoLibrary.SetMovieDetails", {"movieid": movie["movieid"], "title": title})
        _movie_info(kodi, movie["movieid"])
        assert _label(kodi, "ListItem.Title") == title
        time.sleep(1.5)
        kodi.screenshot("08-long-title")  # reviewer: one line, ellipsis, nothing overlapped
    finally:
        kodi.action("back")
        restore()


def test_show_info_seasons_rail(kodi):
    mark = kodi.log_mark()
    sid, seasons = _show_with(kodi, lambda s: len(s) >= 3)
    _show_info(kodi, sid)
    assert kodi.wait_for(f"Integer.IsEqual(Container({RAIL}).NumItems,{len(seasons)})", RAIL_LOAD), \
        (_rail_count(kodi, RAIL), seasons)
    assert kodi.cond(f"Control.IsVisible({RAIL})")
    time.sleep(1)
    kodi.screenshot("08-show")
    kodi.builtin(f"SetFocus({RAIL})")
    assert kodi.wait_for(f"Control.HasFocus({RAIL})", 3)
    time.sleep(1)
    kodi.screenshot("08-show-seasons-rail")
    assert kodi.log_errors_since(mark) == []


def test_specials_season_opens(kodi):
    sid, _ = _show_with(kodi, lambda s: 0 in s)
    _show_info(kodi, sid)
    assert kodi.wait_for(f"Integer.IsGreater(Container({RAIL}).NumItems,0)", RAIL_LOAD)
    n = _rail_count(kodi, RAIL)
    seasons = kodi.info(*[f"Container({RAIL}).ListItemAbsolute({i}).Season" for i in range(n)])
    pos = [f"Container({RAIL}).ListItemAbsolute({i}).Season" for i in range(n)].index(
        next(k for k, v in seasons.items() if v == "0"))  # Kodi lists Specials last
    kodi.builtin(f"SetFocus({RAIL},{pos},absolute)")
    assert kodi.wait_for(f"Control.HasFocus({RAIL}) + String.IsEqual(Container({RAIL}).ListItem.Season,0)", 3)
    kodi.press("Select")
    assert kodi.wait_for(f"!Window.IsActive({INFO}) + Window.IsActive(10025)", 8)
    assert kodi.wait_for(f"String.EndsWith(Container.FolderPath,{SHOWS}{sid}/0/)", 8), _label(kodi, "Container.FolderPath")
    assert kodi.wait_for("Container.Content(episodes)", 5)
    kodi.assert_focus_visible("specials")


def test_season_info_episodes_rail(kodi):
    mark = kodi.log_mark()
    sid, seasons = _show_with(kodi, lambda s: len([n for n in s if n > 0]) >= 2)
    season = [n for n in seasons if n > 0][0]
    episodes = kodi.rpc("VideoLibrary.GetEpisodes", {"tvshowid": sid, "season": season})["limits"]["total"]
    _season_info(kodi, sid, season)
    assert _label(kodi, "ListItem.DBType") == "season"
    assert kodi.wait_for(f"Integer.IsEqual(Container({RAIL}).NumItems,{episodes})", RAIL_LOAD), _rail_count(kodi, RAIL)
    kodi.builtin(f"SetFocus({RAIL},1,absolute)")
    assert kodi.wait_for(f"Control.HasFocus({RAIL})", 3)
    time.sleep(1.2)
    kodi.screenshot("08-season-episodes")
    # an episode in the rail opens that episode's Info
    target = _label(kodi, f"Container({RAIL}).ListItem.DBID")
    kodi.press("Select")
    assert kodi.wait_for(f"Window.IsActive({INFO}) + String.IsEqual(ListItem.DBType,episode) + String.IsEqual(ListItem.DBID,{target})", 8), \
        kodi.info("ListItem.DBType", "ListItem.DBID")
    kodi.assert_focus_visible("episode info from rail")
    assert kodi.log_errors_since(mark) == []


def test_episode_info_title_line(kodi):
    mark = kodi.log_mark()
    sid, _ = _show_with(kodi, lambda s: 1 in s)
    ep = kodi.rpc("VideoLibrary.GetEpisodes", {"tvshowid": sid, "season": 1, "properties": ["title", "episode", "showtitle"],
                                               "sort": {"method": "episode"}, "limits": {"start": 2, "end": 3}})["episodes"][0]
    _episode_info(kodi, sid, 1, ep["episodeid"])
    labels = kodi.info("Control.GetLabel(101)", "Control.GetLabel(102)")
    assert labels["Control.GetLabel(101)"] == ep["showtitle"], labels
    # numbered like every library view: "Season 1 · 03. Title"
    assert labels["Control.GetLabel(102)"] == f"Season 1 · {ep['episode']:02d}. {ep['title']}", labels
    time.sleep(1.5)
    kodi.screenshot("08-episode")
    assert kodi.log_errors_since(mark) == []


def test_focus_walk(kodi):
    """Down from the buttons through plot, cast and rail and back Up: focus always visible."""
    sid, _ = _show_with(kodi, lambda s: len(s) >= 3)
    _show_info(kodi, sid)
    assert kodi.wait_for(f"Integer.IsGreater(Container({RAIL}).NumItems,0)", RAIL_LOAD)
    seen = [kodi.assert_focus_visible("open")]
    for _ in range(4):
        kodi.press("Down")
        seen.append(kodi.assert_focus_visible("down"))
    assert RAIL in seen, seen
    for _ in range(4):
        kodi.press("Up")
        seen.append(kodi.assert_focus_visible("up"))
    assert seen[-1] == PRIMARY, seen
    kodi.press("Right")
    kodi.assert_focus_visible("right")


def test_rail_above_cast(kodi):
    """Seasons/episodes rail sits above the cast rail: Down from the buttons reaches 5000 before 50."""
    sid, _ = _show_with(kodi, lambda s: len(s) >= 3)
    _show_info(kodi, sid)
    assert kodi.wait_for(f"Integer.IsGreater(Container({RAIL}).NumItems,0)", RAIL_LOAD)
    assert kodi.wait_for(f"Integer.IsGreater(Container({CAST}).NumItems,0)", 5), "show has no cast to order against"
    order = []
    for _ in range(4):
        kodi.press("Down")
        order.append(kodi.assert_focus_visible("down"))
    assert RAIL in order and CAST in order and order.index(RAIL) < order.index(CAST), order


def test_movie_without_rail_down_reaches_cast(kodi):
    """No 5000 content (no similar movies): Down from the plot skips it and lands on the cast."""
    for offset in range(6):
        _movie_info(kodi, _movie(kodi, offset)["movieid"])
        time.sleep(RAIL_LOAD / 4)
        if not _rail_count(kodi, RAIL):
            break
        kodi.press("Back")
        assert kodi.wait_for("!Window.IsActive(12003)", 5)
    else:
        pytest.skip("every movie checked has similar movies")
    kodi.builtin("SetFocus(61)")
    assert kodi.wait_for("Control.HasFocus(61)", 3)
    kodi.press("Down")
    assert kodi.assert_focus_visible("down") == CAST


def test_back_returns(kodi, library):
    # from a Home rail
    kodi.rpc("GUI.ActivateWindow", {"window": "home"})
    assert kodi.wait_for("Window.IsActive(home)", 8)
    assert kodi.wait_for("Integer.IsGreater(Container(5300).NumItems,0)", RAIL_LOAD)
    kodi.builtin("SetFocus(5300)")
    assert kodi.wait_for("Control.HasFocus(5300)", 3)
    kodi.press("Select")
    assert kodi.wait_for(f"Window.IsActive({INFO})", 8)
    kodi.press("Back")
    assert kodi.wait_for(f"!Window.IsActive({INFO}) + Window.IsActive(home)", 8)
    # from the library
    _movie_info(kodi, _movie(kodi)["movieid"])
    kodi.press("Back")
    assert kodi.wait_for(f"!Window.IsActive({INFO}) + Window.IsActive(10025) + Container.Content(movies)", 8)


def test_primary_button_plays(kodi):
    """The primary button clicks Kodi's own play button (8, hidden), which starts playback."""
    movie = _movie(kodi, 3)
    restore = Restore(kodi, movie["movieid"])
    try:
        _movie_info(kodi, movie["movieid"])
        assert kodi.wait_for(f"Control.HasFocus({PRIMARY})", 3)
        kodi.press("Select")
        assert kodi.wait_for("Player.HasMedia", 10), "nothing played"
    finally:
        if kodi.cond("Player.HasMedia"):
            kodi.rpc("Player.Stop", {"playerid": 1})
            kodi.wait_for("!Player.HasMedia", 5)
        time.sleep(1)  # Kodi saves the stop position; restore after it
        restore()


def test_hidden_kodi_buttons_answer_clicks(kodi):
    """The ⋯ menu reaches Kodi's buttons by SendClick; they work while hidden (10: choose art)."""
    _movie_info(kodi, _movie(kodi)["movieid"])
    kodi.builtin(f"SendClick({INFO},10)")
    # Kodi asks for the art type in its context menu or, depending on the movie's art, its select dialog
    picker = "Window.IsActive(contextmenu) | Window.IsActive(selectdialog)"
    assert kodi.wait_for(picker, 5)
    kodi.press("Back")
    assert kodi.wait_for(f"Window.IsActive({INFO}) + ![{picker}]", 5)


def test_plot_expands(kodi):
    _movie_info(kodi, _movie(kodi)["movieid"])
    kodi.press("Down")
    assert kodi.wait_for("Control.HasFocus(61)", 3)
    kodi.press("Select")
    assert kodi.wait_for(f"!String.IsEmpty(Window({INFO}).Property(PlotExpanded))", 3)
    kodi.assert_focus_visible("plot expanded")
    time.sleep(0.8)
    kodi.screenshot("08-plot-expanded")
    kodi.press("Select")
    assert kodi.wait_for(f"String.IsEmpty(Window({INFO}).Property(PlotExpanded))", 3)
    kodi.press("Down")
    assert kodi.assert_focus_visible("below plot") in (CAST, RAIL)


def test_watched_clears_resume(kodi):
    """Marking an in-progress movie watched clears its resume point: the primary button turns into
    Play (it would otherwise resume a watched item) and the restart icon goes. Marking it unwatched
    again leaves Play - the resume point is gone, as with Kodi's own Mark as watched."""
    movie = _movie(kodi, 4)
    restore = Restore(kodi, movie["movieid"])
    try:
        kodi.rpc("VideoLibrary.SetMovieDetails", {"movieid": movie["movieid"], "resume": {"position": 600, "total": 3600}})
        _movie_info(kodi, movie["movieid"])
        assert kodi.wait_for(f"String.IsEqual(Control.GetLabel({PRIMARY}),Resume at 10 min)", 3)
        kodi.builtin(f"SetFocus({WATCHED})")
        assert kodi.wait_for(f"Control.HasFocus({WATCHED})", 3)
        kodi.press("Select")
        assert kodi.wait_for(f"String.IsEqual(Window({INFO}).Property(Watched),1)", 5)
        assert kodi.wait_for(f"String.IsEqual(Control.GetLabel({PRIMARY}),Play)", 3), _label(kodi, f"Control.GetLabel({PRIMARY})")
        kodi.screenshot("08-watched-clears-resume")  # reviewer: Play, no restart icon, no progress
        # the restart icon's visibility condition (Control.IsVisible(401) stays stale: Kodi stops
        # updating a control inside a group that has just been hidden)
        assert kodi.cond(f"String.IsEmpty(Window({INFO}).Property(ResumeMinutes)) + String.IsEmpty(Window({INFO}).Property(MinutesLeft))")
        assert _label(kodi, "$VAR[FusionPrimaryTarget]") in ("8", "")  # not resume
        kodi.press("Select")
        assert kodi.wait_for(f"String.IsEqual(Window({INFO}).Property(Watched),0)", 5)
        assert _label(kodi, f"Control.GetLabel({PRIMARY})") == "Play"
        got = kodi.rpc("VideoLibrary.GetMovieDetails", {"movieid": movie["movieid"], "properties": ["resume", "playcount"]})
        assert got["moviedetails"]["resume"]["position"] == 0 and got["moviedetails"]["playcount"] == 0
    finally:
        kodi.action("back")
        restore()


def test_set_info_has_no_library_buttons(kodi):
    """Sets (and music videos, files) are not handled by scripts/info.py: no watched, favourite or
    ⋯ button, whose DBID would otherwise be read as a show's."""
    sets = kodi.rpc("VideoLibrary.GetMovieSets", {"limits": {"start": 0, "end": 1}}).get("sets") or []
    if not sets:
        pytest.skip("no movie sets in this library")
    view = _open_library(kodi, "videodb://movies/sets/", "sets")
    _focus_item(kodi, view, "DBID", sets[0]["setid"])
    kodi.press("Info")
    assert kodi.wait_for(f"Window.IsActive({INFO}) + String.IsEqual(ListItem.DBType,set)", 8)
    time.sleep(1)
    kodi.screenshot("08-set")
    kodi.assert_focus_visible("set info")  # Kodi focuses the set's movies (list 50)
    assert _label(kodi, "Control.GetLabel(1051)") == "Movies"  # rail header for a set
    for cid in (FAVOURITE, WATCHED, MORE):
        assert not kodi.cond(f"Control.IsVisible({cid})"), cid
    assert _label(kodi, f"Control.GetLabel({PRIMARY})") == "Browse"
    assert _label(kodi, f"Window({INFO}).Property(Watched)") == ""


def test_home_episode_has_episodes_rail(kodi, library):
    """An episode opened from a Home plugin rail (no TvShowDBID on the item) still lists its season."""
    kodi.rpc("GUI.ActivateWindow", {"window": "home"})
    assert kodi.wait_for("Window.IsActive(home)", 8)
    assert kodi.wait_for("Integer.IsGreater(Container(5200).NumItems,0)", RAIL_LOAD)
    kodi.builtin("SetFocus(5200)")
    assert kodi.wait_for("Control.HasFocus(5200)", 3)
    kodi.press("Select")
    assert kodi.wait_for(f"Window.IsActive({INFO}) + String.IsEqual(ListItem.DBType,episode)", 8)
    assert kodi.wait_for(f"Integer.IsGreater(Container({RAIL}).NumItems,0)", RAIL_LOAD), \
        kodi.info("ListItem.TvShowDBID", f"Window({INFO}).Property(ShowPath)")
    assert kodi.cond(f"Control.IsVisible({RAIL + 1})")


def test_ratings_with_their_sources(kodi):
    """The info page names each rating's source: IMDb, Rotten Tomatoes critics as a percentage (Kodi keeps
    6.7 for 67 %), TMDB. Picks a movie that has all three."""
    movies = kodi.rpc("VideoLibrary.GetMovies", {"properties": ["ratings"], "sort": {"method": "title"}})["movies"]
    movie = next((m for m in movies if {"imdb", "themoviedb", "tomatometerallcritics"} <= set(m["ratings"])), None)
    if movie is None:
        pytest.skip("no movie with IMDb, TMDB and Rotten Tomatoes ratings")
    _movie_info(kodi, movie["movieid"])
    expected = str(round(movie["ratings"]["tomatometerallcritics"]["rating"] * 10))
    assert kodi.wait_for(f"String.IsEqual(Window(12003).Property(Tomatometer),{expected})", 5)
    assert kodi.info("ListItem.Rating(imdb)")["ListItem.Rating(imdb)"]
    assert kodi.info("ListItem.Rating(themoviedb)")["ListItem.Rating(themoviedb)"]
    assert "<include>FusionRatings</include>" in (ROOT / "xml" / "DialogVideoInfo.xml").read_text()


def test_title_logo_and_smooth_open():
    """The title is the item's logo where it has one (clearlogo, else the "logo" art beside the media; the
    show's for episodes and seasons), else the text. Opening fades only the backdrop art under opaque
    gradients (no hard edge mid-fade), and the rail hides until its new list replaces the last item's."""
    info = (ROOT / "xml" / "DialogVideoInfo.xml").read_text()
    fusion = (ROOT / "xml" / "Includes_Fusion.xml").read_text()
    assert "$VAR[FusionInfoLogo]" in info and info.count("$EXP[fusion_info_has_logo]") == 4
    logo = fusion[fusion.index('<variable name="FusionInfoLogo">'):]
    logo = logo[:logo.index("</variable>")]
    for art in ("tvshow.clearlogo", "tvshow.logo", "ListItem.Art(clearlogo)", "ListItem.Art(logo)"):
        assert art in logo, art
    hero = fusion[fusion.index('<include name="FusionHero">'):]
    hero = hero[:hero.index("</definition>")]
    art, gradients = hero.split("fusion/gradient_left.png")[0], hero.split("$PARAM[art]")[1]
    assert "WindowOpen" in art and "animation" not in gradients
    assert '<param name="loading" value="Container(5000).IsUpdating" />' in info
    assert "ClearProperty(Tomatometer,12003)" in info


def _context_choose(kodi, label):
    """Open Kodi's context menu on the focused control and click the entry labelled `label`."""
    kodi.press("ContextMenu")
    assert kodi.wait_for("Window.IsActive(contextmenu)", 5), "context menu did not open"
    time.sleep(0.6)
    labels = kodi.info(*[f"Control.GetLabel({1001 + i})" for i in range(20)])
    ids = [1001 + i for i in range(20) if labels[f"Control.GetLabel({1001 + i})"] == label]
    assert ids, (label, labels)
    kodi.press(*["Down"] * (ids[0] - 1001))  # the menu opens on its first entry
    assert kodi.wait_for(f"Control.HasFocus({ids[0]})", 3)
    kodi.press("Select")


def test_season_info_from_seasons_rail(kodi):
    """Information on a season in a show's Seasons rail opens the full season page: Kodi reloads a
    season from the library by its path, so the rail must hold library items, not plugin ones."""
    sid, seasons = _show_with(kodi, lambda s: len([n for n in s if n > 0]) >= 2)
    season = [n for n in seasons if n > 0][-1]
    seasonid = next(x["seasonid"] for x in kodi.rpc("VideoLibrary.GetSeasons", {
        "tvshowid": sid, "properties": ["season"]})["seasons"] if x["season"] == season)
    _show_info(kodi, sid)
    assert kodi.wait_for(f"Integer.IsGreater(Container({RAIL}).NumItems,0)", RAIL_LOAD)
    _focus_item(kodi, RAIL, "Season", season)
    _context_choose(kodi, "Information")
    assert kodi.wait_for(f"Window.IsActive({INFO}) + String.IsEqual(ListItem.DBType,season) + "
                         f"String.IsEqual(ListItem.DBID,{seasonid})", 8), kodi.info("ListItem.DBType", "ListItem.DBID")
    assert _label(kodi, "ListItem.Art(tvshow.fanart)"), "season page has no backdrop"
    assert kodi.wait_for(f"Control.IsVisible({MORE}) + Control.IsVisible({WATCHED})", 3), "library buttons hidden"
    time.sleep(1)
    kodi.screenshot("08-season-from-rail")


def test_info_from_rail_loads_its_own_state(kodi):
    """Information on a similar movie swaps the dialog's item without reopening it: the page state
    (resume, watched, Tomatometer) must follow the new title, not keep the previous one's."""
    movies = kodi.rpc("VideoLibrary.GetMovies", {"properties": ["resume"],
                      "filter": {"field": "inprogress", "operator": "true", "value": ""}})
    if not movies.get("movies"):
        pytest.skip("no movie in progress in this library")
    _movie_info(kodi, movies["movies"][0]["movieid"])
    assert kodi.wait_for(f"!String.IsEmpty(Window({INFO}).Property(ResumeMinutes))", 5)
    if not kodi.wait_for(f"Integer.IsGreater(Container({RAIL}).NumItems,0)", RAIL_LOAD):
        pytest.skip("this movie has no similar movies")
    n = _rail_count(kodi, RAIL)
    got = kodi.info(*[f"Container({RAIL}).ListItemAbsolute({i}).PercentPlayed" for i in range(n)])
    pos = next((i for i in range(n) if got[f"Container({RAIL}).ListItemAbsolute({i}).PercentPlayed"] in ("", "0")), None)
    if pos is None:
        pytest.skip("every similar movie is in progress")
    kodi.builtin(f"SetFocus({RAIL},{pos},absolute)")
    assert kodi.wait_for(f"Control.HasFocus({RAIL})", 3)
    target = _label(kodi, f"Container({RAIL}).ListItem.DBID")
    _context_choose(kodi, "Information")
    assert kodi.wait_for(f"Window.IsActive({INFO}) + String.IsEqual(ListItem.DBID,{target})", 8)
    assert kodi.wait_for(f"String.IsEmpty(Window({INFO}).Property(ResumeMinutes))", 5), \
        ("previous movie's resume kept", _label(kodi, f"Window({INFO}).Property(ResumeMinutes)"))
    tomato = _label(kodi, "ListItem.Rating(tomatometerallcritics)")
    want = str(round(float(tomato) * 10)) if tomato else ""
    assert kodi.wait_for(f"String.IsEqual(Window({INFO}).Property(Tomatometer),{want})" if want
                         else f"String.IsEmpty(Window({INFO}).Property(Tomatometer))", 5), \
        ("Tomatometer", _label(kodi, f"Window({INFO}).Property(Tomatometer)"), want)
