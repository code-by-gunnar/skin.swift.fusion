"""Library views 54-57 (Big list, Banners, Seasons, Sets): offered only where they render, show the
focused item's details, fall back when art or plot is missing. Every test puts back the view it
found (Kodi remembers the view per content type) and any artwork it cleared."""
import re
import sys
import time
from contextlib import contextmanager
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "tools"))

import pytest

import lint
from test_library import MOVIES, SHOWS, _open, _show

ROOT = Path(__file__).resolve().parent.parent
XML = ROOT / "xml"
SETS = "videodb://movies/sets/"
ALL_VIEWS = tuple(range(50, 64))
NEW_FILES = {54: "View_54_BigList.xml", 55: "View_55_BannerList.xml",
             56: "View_56_Seasons.xml", 57: "View_57_Sets.xml", 58: "View_58_MediaInfo.xml",
             59: "View_59_PosterList.xml", 60: "View_60_MediaInfo2.xml", 61: "View_61_MediaInfo3.xml",
             62: "View_62_InfoList.xml", 63: "View_63_FanartList.xml"}
LABELS = {50: "List", 54: "Big list", 55: "Banners", 56: "Seasons", 57: "Sets", 58: "Media info", 59: "Poster list",
          60: "Media info 2", 61: "Media info 3", 62: "Info list", 63: "Fanart list"}
SHOW_ART = ("banner", "landscape", "fanart")


@pytest.fixture(autouse=True)
def back_home(kodi):
    yield
    kodi.rpc("GUI.ActivateWindow", {"window": "home"})
    kodi.wait_for("Window.IsActive(home)", 8)


def _current(kodi):
    shown = [v for v in ALL_VIEWS if kodi.cond(f"Control.IsVisible({v})")]
    assert len(shown) == 1, f"visible views {shown}"
    return shown[0]


def _set_view(kodi, view):
    kodi.builtin(f"Container.SetViewMode({view})")
    assert kodi.wait_for(f"Control.IsVisible({view})", 5), f"view {view} not shown"


@contextmanager
def _switched(kodi, view):
    """Shows `view` in the current folder and puts back the view the folder had."""
    original = _current(kodi)
    try:
        _set_view(kodi, view)
        assert kodi.info("Container.ViewMode")["Container.ViewMode"] == LABELS[view]
        yield
    finally:
        _set_view(kodi, original)


def _focus(kodi, view, index=0):
    """Focuses the index-th real item. Kodi's ".." (on by default, owner's choice) takes position 0
    but is not counted by Container.CurrentItem."""
    position = index + 1 if kodi.cond("Container.HasParent") else index
    kodi.builtin(f"SetFocus({view},{position},absolute)")
    assert kodi.wait_for(f"Control.HasFocus({view}) + Integer.IsEqual(Container({view}).CurrentItem,{index + 1})", 3)
    kodi.assert_focus_visible(f"view {view}")


def _labels(kodi, view):
    ids = [f"Control.GetLabel({view}0{n})" for n in (1, 2, 3)]
    got = kodi.info(*ids)
    return [got[i] for i in ids]


# ---------- static ----------

def test_views_registered_and_lint():
    nav = (XML / "MyVideoNav.xml").read_text()
    assert "<views>51,53,59,56,57,55,54,63,62,52,50,58,60,61</views>" in nav
    for view, name in NEW_FILES.items():
        assert f"<include>{Path(name).stem}</include>" in nav
    listed = {l.strip() for l in (ROOT / "tools" / "bespoke.txt").read_text().splitlines()}
    assert set(NEW_FILES.values()) <= listed
    assert lint.run(ROOT, listed) == []
    # one viewtype per view and none Kodi might pick as a content type's default ("list", "auto")
    files = [XML / f for f in ("View_50_RowList.xml", "View_51_PosterGrid.xml", "View_52_LandscapeGrid.xml",
                               "View_53_EpisodeList.xml", *NEW_FILES.values())]
    types = []
    for f in files:
        text = f.read_text()
        types += re.findall(r"<viewtype[^>]*>(\w+)</viewtype>", text)
        types += re.findall(r'<param name="viewtype" value="(\w+)"', text)
    # Kodi restores a view by id and falls back to its type: types may repeat, but never "list" or
    # "auto", which Kodi asks for as some content types' default and would land on a bespoke view
    assert len(types) == len(files), types
    assert not {"list", "auto"} & set(types)


def test_hero_shared_by_info_and_views():
    consts = (XML / "Constants.xml").read_text()
    assert 'name="hero_art_w">1280<' in consts and 'name="hero_art_h">720<' in consts
    inc = (XML / "Includes_Fusion.xml").read_text()
    hero = inc.split('<include name="FusionHero">')[1].split("</include>")[0]
    art = hero.split("$PARAM[art]")[0].rsplit('<control type="image">', 1)[1]
    assert "<right>0</right>" in art and "<top>0</top>" in art
    assert "<width>hero_art_w</width>" in art and "<height>hero_art_h</height>" in art
    assert 'colordiffuse="surface_base">fusion/gradient_left.png' in hero
    assert 'colordiffuse="surface_base">fusion/gradient_bottom.png' in hero
    info = (XML / "DialogVideoInfo.xml").read_text()
    assert re.search(r'<include content="FusionHero">\s*<param name="art" value="\$VAR\[FusionInfoBackdrop\]"', info)
    showcase = inc.split('<include name="FusionShowcase">')[1].split('<include name="FusionSetStrip">')[0]
    assert '<include content="FusionHero">' in showcase


# ---------- live ----------

def test_views_offered_only_where_they_render(kodi):
    _open(kodi, "videodb://movies/genres/", "genres")
    for view in NEW_FILES:
        assert not kodi.cond(f"Control.IsVisible({view})")
    _open(kodi, MOVIES, "movies")
    original = _current(kodi)
    try:
        for view in (55, 56, 57):  # banners: shows only; seasons; sets
            kodi.builtin(f"Container.SetViewMode({view})")
            time.sleep(0.8)
            assert not kodi.cond(f"Control.IsVisible({view})"), f"view {view} offered for movies"
            assert kodi.info("Container.ViewMode")["Container.ViewMode"] != LABELS[view]
    finally:
        _set_view(kodi, original)


def test_big_list(kodi):
    mark = kodi.log_mark()
    _open(kodi, MOVIES, "movies")
    with _switched(kodi, 54):
        _focus(kodi, 54, 0)
        assert kodi.info("Container(54).ListItem.Plot")["Container(54).ListItem.Plot"]
        kodi.press("Down")
        kodi.assert_focus_visible("big list after Down")
        time.sleep(1.5)
        kodi.screenshot("p6-view-54")
    assert kodi.log_errors_since(mark) == []


def _show_art(kodi, sid):
    got = kodi.rpc("VideoLibrary.GetTVShowDetails", {"tvshowid": sid, "properties": ["art"]})["tvshowdetails"]["art"]
    return {k: got.get(k) for k in SHOW_ART}


def test_banner_list_and_missing_art(kodi):
    """Show 0 loses its banner (fanart in the banner shape), show 1 all its wide art (title card)."""
    mark = kodi.log_mark()
    _open(kodi, SHOWS, "tvshows")
    with _switched(kodi, 55):
        first = 1 if kodi.cond("Container.HasParent") else 0  # Kodi's ".." takes position 0
        _focus(kodi, 55, 0)
        _focus(kodi, 55, 2)
        column = kodi.info("Container(55).Column")["Container(55).Column"]
        assert column == str((2 + first) % 2), "not 2 per row"
        time.sleep(1.5)
        kodi.screenshot("p6-view-55")
        ids = [int(kodi.info(f"Container(55).ListItemAbsolute({i}).DBID")[f"Container(55).ListItemAbsolute({i}).DBID"])
               for i in (first, first + 1)]
        before = {sid: _show_art(kodi, sid) for sid in ids}
        try:
            kodi.rpc("VideoLibrary.SetTVShowDetails", {"tvshowid": ids[0], "art": {"banner": None}})
            kodi.rpc("VideoLibrary.SetTVShowDetails", {"tvshowid": ids[1], "art": {k: None for k in SHOW_ART}})
            kodi.rpc("GUI.ActivateWindow", {"window": "home"})
            _open(kodi, SHOWS, "tvshows")
            assert _current(kodi) == 55
            key = f"Container(55).ListItemAbsolute({first + 1}).Art(fanart)"
            assert kodi.info(key)[key] == ""
            _focus(kodi, 55, 2)  # both tiles of the first row unfocused
            time.sleep(1.5)
            kodi.screenshot("p6-view-55-missing-art")
        finally:
            for sid, art in before.items():
                kodi.rpc("VideoLibrary.SetTVShowDetails", {"tvshowid": sid, "art": art})
        assert {sid: _show_art(kodi, sid) for sid in ids} == before
    assert kodi.log_errors_since(mark) == []


@pytest.mark.parametrize("path,content", [(MOVIES, "movies"), (SHOWS, "tvshows")])
def test_view_button_goes_in_alphabetical_order(kodi, path, content):
    """From the default Poster grid, the View button steps through the views by name and comes back."""
    _open(kodi, path, content)
    start = _current(kodi)
    _set_view(kodi, 51)
    names = []
    try:
        for _ in range(len(ALL_VIEWS)):
            names.append(kodi.info("Container.ViewMode")["Container.ViewMode"])
            kodi.builtin("Container.NextViewMode")
            time.sleep(0.4)
            if kodi.cond("Control.IsVisible(51)"):
                break
    finally:
        _set_view(kodi, start)
    by_name = sorted(names)
    first = by_name.index("Poster grid")
    assert names == by_name[first:] + by_name[:first], names
    assert "Media info 2" in names and len(names) >= 9


def test_seasons_view(kodi):
    mark = kodi.log_mark()
    sid = _show(kodi, lambda seasons: len([n for n in seasons if n > 0]) >= 2)
    _open(kodi, f"{SHOWS}{sid}/", "seasons")
    with _switched(kodi, 56):
        _focus(kodi, 56, 0)
        if kodi.cond("Container(56).ListItem.IsParentFolder"):
            _focus(kodi, 56, 1)
        time.sleep(0.5)
        title, meta, plot = _labels(kodi, 56)
        item = kodi.info("Container(56).ListItem.Label", "Container(56).ListItem.Property(TotalEpisodes)",
                         "Container.ShowPlot", "Container(56).ListItem.Plot")
        assert title == item["Container(56).ListItem.Label"]
        assert meta.startswith(f'{item["Container(56).ListItem.Property(TotalEpisodes)"]} episodes'), meta
        assert plot == (item["Container(56).ListItem.Plot"] or item["Container.ShowPlot"])
        assert kodi.cond("Control.IsVisible(5603)") == bool(plot)
        time.sleep(1.5)
        kodi.screenshot("p6-view-56")
    assert kodi.log_errors_since(mark) == []


def test_sets_view(kodi):
    """Sets here have no art or plot of their own: the strip of their movies, count and years carry it."""
    mark = kodi.log_mark()
    _open(kodi, SETS, "sets")
    with _switched(kodi, 57):
        _focus(kodi, 57, 0)
        assert kodi.wait_for("Integer.IsGreater(Container(5710).NumItems,0)", 5), "set's movies not listed"
        time.sleep(0.5)
        count = kodi.info("Container(5710).NumItems")["Container(5710).NumItems"]
        title, meta, plot = _labels(kodi, 57)
        assert title == kodi.info("Container(57).ListItem.Label")["Container(57).ListItem.Label"]
        assert meta.startswith(f"{count} movies"), meta
        assert kodi.cond("Control.IsVisible(5703)") == bool(plot)
        path = kodi.info("Container(57).ListItem.FolderPath")["Container(57).ListItem.FolderPath"]
        time.sleep(1.5)
        kodi.screenshot("p6-view-57")
    # the movies inside a set: the view is offered there too, with each movie's details
    base = path.split("?")[0]
    kodi.rpc("GUI.ActivateWindow", {"window": "videos", "parameters": [path, "return"]})
    assert kodi.wait_for(f"Window.IsActive(10025) + String.StartsWith(Container.FolderPath,{base})", 10)
    assert kodi.wait_for("Container.Content(movies)", 5)
    time.sleep(0.5)
    with _switched(kodi, 57):
        _focus(kodi, 57, 0)
        time.sleep(0.5)
        title, meta, plot = _labels(kodi, 57)
        movie = kodi.info("Container(57).ListItem.Label", "Container(57).ListItem.Year", "Container(57).ListItem.Plot")
        assert title == movie["Container(57).ListItem.Label"]
        assert meta.startswith(movie["Container(57).ListItem.Year"]), meta
        assert plot == movie["Container(57).ListItem.Plot"]
        assert not kodi.cond("Control.IsVisible(5710)")
        time.sleep(1.5)
        kodi.screenshot("p6-view-57-set-movies")
    assert kodi.log_errors_since(mark) == []


def _block(text, start, end="</definition>"):
    part = text[text.index(start):]
    return part[:part.index(end)]


def test_watched_state_in_front_of_titles():
    """Eminence style: every library row draws the watched icon (check / pie / crossed-out eye) in front
    of its title, tiles carry a chip for watched and partly watched only, and no count pill is left."""
    fusion = (XML / "Includes_Fusion.xml").read_text()
    rows = {"FusionViewRow": _block((XML / "Includes_Views.xml").read_text(), '<include name="FusionViewRow">'),
            "View_50": (XML / "View_50_RowList.xml").read_text(),
            "FusionBigRow": _block(fusion, '<include name="FusionBigRow">')}
    for name, row in rows.items():
        icon = row.index('<include content="FusionStatusIcon">')
        assert icon < row.index("$VAR[FusionItemTitle]"), f"{name}: the icon comes after the title"
    card = _block(fusion, '<include name="TileCard">')
    assert "<include>FusionStatusChip</include>" in card
    chip = _block(fusion, '<include name="FusionStatusChip">')
    assert "$EXP[fusion_item_watched]" in chip and "$EXP[fusion_item_partial]" in chip
    assert "fusion/icons/eye-off.png" in chip  # unwatched is marked on library tiles too
    shown = re.search(r'<expression name="fusion_chip_shown">([^<]*)<', fusion).group(1)
    assert "Window.IsActive(videos)" in shown  # every state in the library; Home stays as it was
    icon = _block(fusion, '<include name="FusionStatusIcon">')
    assert "fusion/icons/eye-off.png" in icon
    every = "".join(p.read_text() for p in XML.glob("*.xml"))
    assert "FusionStatusBadge" not in every and "badge_pill" not in every


def test_episodes_numbered_alike_in_every_view():
    """One "03. Title" for episodes: rows, details panels, big rows and a season's tiles."""
    fusion = (XML / "Includes_Fusion.xml").read_text()
    item = _block(fusion, '<variable name="FusionItemTitle">', "</variable>")
    assert "$VAR[FusionEpisodeTitle]" in item
    tile = _block(fusion, '<variable name="FusionTileTitle">', "</variable>")
    assert "$VAR[FusionEpisodeTitle]" in tile
    number = _block(fusion, '<variable name="FusionEpisodeTitle">', "</variable>")
    assert "0$INFO[ListItem.Episode,,. ]" in number  # zero-padded like Kodi's own episode labels
    views = (XML / "Includes_Views.xml").read_text()
    assert "FusionDetailTitle" not in views and "ListItem.Season,,x" not in views


def _codec_name(variable, codec):
    """Evaluates a Fusion codec variable for one codec string, as Kodi would (case-insensitive)."""
    text = _block((XML / "Includes_Fusion.xml").read_text(), f'<variable name="{variable}">', "</variable>")
    for cond, value in re.findall(r'<value(?: condition="([^"]*)")?>([^<]*)</value>', text):
        if not cond:
            return None  # fell through to the raw codec
        def term(t):
            fn, arg = re.fullmatch(r"String\.(\w+)\(ListItem\.\w+,(.*)\)", t.strip()).groups()
            arg, c = arg.lower(), codec.lower()
            return {"IsEqual": c == arg, "StartsWith": c.startswith(arg), "Contains": arg in c}[fn]
        if any(all(term(t) for t in alt.split("+")) for alt in cond.split("|")):
            return value


def test_codec_names_cover_the_library(kodi):
    """Every audio and video codec in the library gets a name; Atmos in any spelling says Atmos."""
    movies = kodi.rpc("VideoLibrary.GetMovies", {"properties": ["streamdetails"]})["movies"]
    episodes = kodi.rpc("VideoLibrary.GetEpisodes", {"properties": ["streamdetails"]})["episodes"]
    audio, video = set(), set()
    for item in movies + episodes:
        audio |= {s["codec"] for s in item["streamdetails"]["audio"][:1] if s["codec"]}
        video |= {s["codec"] for s in item["streamdetails"]["video"][:1] if s["codec"]}
    for codec in audio:
        name = _codec_name("FusionAudioCodec", codec)
        assert name, f"audio codec {codec!r} shown raw"
        assert ("atmos" in codec.lower()) == ("Atmos" in name), (codec, name)
    for codec in video:
        assert _codec_name("FusionVideoCodec", codec), f"video codec {codec!r} shown raw"
    # the spellings seen on the owner's Shield and Mac
    assert _codec_name("FusionAudioCodec", "eac3_ddp_atmos") == "Dolby Digital+ Atmos"
    assert _codec_name("FusionAudioCodec", "truehd atmos") == "Dolby TrueHD Atmos"
    assert _codec_name("FusionAudioCodec", "dts-hd ma") == "DTS-HD MA"
    assert _codec_name("FusionAudioCodec", "dca") == "DTS"  # ffmpeg's name for DTS core
    assert _codec_name("FusionAudioCodec", "he_aac") == "AAC"
    assert _codec_name("FusionVideoCodec", "x264") == "H.264"


def test_media_info_view_registered():
    """Eminence's Media info (58): offered in the video library for movies, shows, seasons, episodes, sets."""
    nav = (ROOT / "xml" / "MyVideoNav.xml").read_text()
    assert "58" in nav[nav.index("<views>"):nav.index("</views>")].split(",")
    assert "<include>View_58_MediaInfo</include>" in nav
    view = (ROOT / "xml" / "View_58_MediaInfo.xml").read_text()
    for content in ("movies", "tvshows", "seasons", "episodes", "sets"):
        assert f"Container.Content({content})" in view
    assert '<include content="FusionViewList">' in view
    shared = (ROOT / "xml" / "Includes_Views.xml").read_text()
    assert '<include content="FusionStatusIcon">' in _block(shared, '<include name="FusionViewRow">')
    # the Eminence-style views built on the shared list (61 is a banner list of its own)
    for vid in (59, 60, 62, 63):
        assert '<include content="FusionViewList">' in (ROOT / "xml" / NEW_FILES[vid]).read_text()


# ---------- Left and Right out of a view ----------

LIST_VIEWS = (50, 54, 58, 59, 60, 61, 62, 63)  # one item per row: Left/Right leave from any row


def _position(kodi, view):
    key = f"Container({view}).CurrentItem"
    return kodi.info(key)[key]


def _shortcuts(kodi, view):
    """From the focused item: Right lands on the View button, Left on the top bar, and Down from
    either comes back to the same item."""
    item = _position(kodi, view)
    kodi.press("Right")
    assert kodi.wait_for("Control.HasFocus(2)", 3), f"view {view}: Right went to {kodi.focused()}"
    kodi.press("Down")
    assert kodi.wait_for(f"Control.HasFocus({view})", 3), f"view {view}: Down went to {kodi.focused()}"
    assert _position(kodi, view) == item
    return item


def _left_to_top_bar(kodi, view):
    item = _position(kodi, view)
    kodi.press("Left")
    assert kodi.wait_for("ControlGroup(9000).HasFocus", 3), f"view {view}: Left went to {kodi.focused()}"
    kodi.assert_focus_visible(f"view {view} left")
    kodi.press("Down")
    assert kodi.wait_for(f"Control.HasFocus({view})", 3), f"view {view}: Down went to {kodi.focused()}"
    assert _position(kodi, view) == item


def test_every_view_uses_the_shared_ways_out():
    for name in ("View_50_RowList.xml", "View_51_PosterGrid.xml", "View_52_LandscapeGrid.xml",
                 "View_53_EpisodeList.xml", "View_54_BigList.xml", "View_55_BannerList.xml",
                 "View_61_MediaInfo3.xml", "Includes_Views.xml"):
        text = (XML / name).read_text()
        assert text.count("<include>LibraryViewNav</include>") == 1, name
        assert "<onup>" not in text, name


@pytest.mark.parametrize("view", LIST_VIEWS)
def test_left_right_leave_a_list(kodi, view):
    _open(kodi, SHOWS, "tvshows")
    with _switched(kodi, view):
        _focus(kodi, view, 3)
        _shortcuts(kodi, view)
        _left_to_top_bar(kodi, view)


@pytest.mark.parametrize("view,columns", [(51, 7), (52, 4), (55, None)])
def test_left_right_leave_a_grid_at_its_edges(kodi, view, columns):
    """Inside a row Left/Right move between tiles; they leave only from the last and first column."""
    _open(kodi, SHOWS, "tvshows")
    original = _current(kodi)
    _set_view(kodi, view)
    try:
        kodi.builtin(f"SetFocus({view},0,absolute)")
        assert kodi.wait_for(f"Control.HasFocus({view}) + Container({view}).Column(0)", 3)
        moved = 0
        while kodi.cond(f"Control.HasFocus({view})") and moved < 12:
            last = _position(kodi, view)
            kodi.press("Right")
            moved += 1
        assert kodi.cond("Control.HasFocus(2)"), kodi.focused()
        if columns:
            assert moved == columns
        kodi.press("Down")
        assert kodi.wait_for(f"Control.HasFocus({view})", 3)
        assert _position(kodi, view) == last
        for _ in range(moved - 1):
            kodi.press("Left")
        assert kodi.cond(f"Control.HasFocus({view}) + Container({view}).Column(0)"), kodi.focused()
        _left_to_top_bar(kodi, view)
    finally:
        _set_view(kodi, original)


def test_left_right_leave_the_episode_list(kodi):
    sid = _show(kodi, lambda seasons: 1 in seasons)
    _open(kodi, f"{SHOWS}{sid}/1/", "episodes")
    assert _current(kodi) == 53
    _focus(kodi, 53, 0)
    _shortcuts(kodi, 53)
    _left_to_top_bar(kodi, 53)


@pytest.mark.parametrize("view", [56, 57])
def test_left_right_leave_a_row_at_its_ends(kodi, view):
    """Seasons and Sets are one sideways row."""
    if view == 56:
        sid = _show(kodi, lambda seasons: len([n for n in seasons if n > 0]) >= 2)
        _open(kodi, f"{SHOWS}{sid}/", "seasons")
    else:
        _open(kodi, SETS, "sets")
    with _switched(kodi, view):
        kodi.builtin(f"SetFocus({view},0,absolute)")
        assert kodi.wait_for(f"Control.HasFocus({view}) + Integer.IsEqual(Container({view}).Position,0)", 3)
        _left_to_top_bar(kodi, view)
        kodi.press("Right")
        assert kodi.cond(f"Control.HasFocus({view})"), "Right left the row before its end"
        total = int(kodi.info(f"Container({view}).NumItems")[f"Container({view}).NumItems"])
        kodi.builtin(f"SetFocus({view},{total if kodi.cond('Container.HasParent') else total - 1},absolute)")
        assert kodi.wait_for(f"Integer.IsEqual(Container({view}).CurrentItem,{total})", 3)
        _shortcuts(kodi, view)


@pytest.mark.parametrize("path", ["videodb://movies/genres/", "sources://video/"])
def test_right_leaves_a_folder_with_only_the_list(kodi, path):
    """The View button takes focus even where List is the only view."""
    _open(kodi, path)
    assert _current(kodi) == 50
    _focus(kodi, 50, 0)
    _shortcuts(kodi, 50)
    _left_to_top_bar(kodi, 50)
