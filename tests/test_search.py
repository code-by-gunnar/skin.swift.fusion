import re
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "tools"))

import pytest

import lint

ROOT = Path(__file__).resolve().parent.parent
SEARCH = 1121  # Custom_1121_Search.xml (1100-1110 are Estuary custom windows)
EDIT, MOVIES, SHOWS, EPISODES = 9100, 9110, 9120, 9130
RAILS = (MOVIES, SHOWS, EPISODES)
HINT, NO_RESULTS = 9140, 9141
LOAD = 8


def _shown(kodi, rail):
    """A rail is shown when its header (rail id + 1) is visible and its list can be used."""
    return kodi.cond(f"Control.IsVisible({rail + 1}) + Control.IsEnabled({rail})")


def _hidden(kodi, rail):
    return kodi.cond(f"!Control.IsVisible({rail + 1}) + !Control.IsEnabled({rail})")


def _labels(kodi, rail, field="Label"):
    n = int(kodi.info(f"Container({rail}).NumItems")[f"Container({rail}).NumItems"] or 0)
    keys = [f"Container({rail}).ListItemAbsolute({i}).{field}" for i in range(n)]
    got = kodi.info(*keys) if keys else {}
    return [got[k] for k in keys]


def _open(kodi):
    kodi.rpc("GUI.ActivateWindow", {"window": "home"})
    assert kodi.wait_for("Window.IsActive(home)", 8)
    kodi.builtin(f"ActivateWindow({SEARCH})")
    assert kodi.wait_for(f"Window.IsActive({SEARCH}) + Control.HasFocus({EDIT})", 8)


def _type(kodi, text):
    """Type into the edit control as a remote user would: Select opens Kodi's keyboard, text, done."""
    kodi.builtin(f"SetFocus({EDIT})")
    assert kodi.wait_for(f"Control.HasFocus({EDIT})", 3)
    kodi.press("Select")
    assert kodi.wait_for("Window.IsActive(virtualkeyboard)", 5), "keyboard did not open"
    kodi.rpc("Input.SendText", {"text": text, "done": True})
    assert kodi.wait_for(f"!Window.IsActive(virtualkeyboard) + Control.HasFocus({EDIT})", 5)
    got = kodi.info(f"Control.GetLabel({EDIT}).index(1)")[f"Control.GetLabel({EDIT}).index(1)"]
    assert got == text, got


@pytest.fixture(autouse=True)
def leave_home(kodi):
    yield
    kodi.rpc("GUI.ActivateWindow", {"window": "home"})
    kodi.wait_for("Window.IsActive(home)", 8)


def test_search_passes_strict_lint():
    listed = {l.strip() for l in (ROOT / "tools" / "bespoke.txt").read_text().splitlines()}
    assert "Custom_1121_Search.xml" in listed
    assert lint.run(ROOT, listed, strict_only=True) == []


def test_empty_query(kodi):
    mark = kodi.log_mark()
    _open(kodi)
    _type(kodi, "")
    assert kodi.wait_for(f"Control.IsVisible({HINT}) + !Control.IsVisible({NO_RESULTS})", 3)
    for rail in RAILS:
        assert _hidden(kodi, rail), f"rail {rail} shown for an empty query"
    assert kodi.assert_focus_visible("empty query") == EDIT
    for key in ("Down", "Down"):  # nothing below: focus stays on a visible control
        kodi.press(key)
        assert kodi.assert_focus_visible(f"{key} on empty") == EDIT
    kodi.press("Up")
    kodi.assert_focus_visible("Up to top bar")
    assert kodi.cond("Control.HasFocus(9013)"), "Up from the field did not reach the Search tab"
    kodi.press("Down")
    assert kodi.assert_focus_visible("Down from top bar") == EDIT
    time.sleep(0.8)
    kodi.screenshot("10-search-empty")
    assert kodi.log_errors_since(mark) == []


def test_results_while_typing_and_navigation(kodi):
    mark = kodi.log_mark()
    _open(kodi)
    _type(kodi, "The")
    # the rails refresh from the label alone: focus never left the edit control
    assert kodi.wait_for(" + ".join(f"Integer.IsGreater(Container({r}).NumItems,0)" for r in RAILS), LOAD)
    assert kodi.cond(f"Control.HasFocus({EDIT})")
    for rail, field in ((MOVIES, "Title"), (SHOWS, "TVShowTitle"), (EPISODES, "Title")):
        assert _shown(kodi, rail)
        titles = _labels(kodi, rail, field)
        assert titles and all("the" in t.lower() for t in titles), (rail, titles[:5])
    assert set(_labels(kodi, EPISODES, "DBType")) == {"episode"}
    assert not kodi.cond(f"Control.IsVisible({HINT}) | Control.IsVisible({NO_RESULTS})")
    time.sleep(1.5)  # artwork
    kodi.screenshot("10-search-results")
    kodi.screenshot("p4-search-results")
    seen = []
    for _ in RAILS:
        kodi.press("Down")
        seen.append(kodi.assert_focus_visible("down"))
    assert seen == list(RAILS)
    kodi.press("Down")
    assert kodi.assert_focus_visible("down past last") == EPISODES
    for expected in (SHOWS, MOVIES, EDIT):
        kodi.press("Up")
        assert kodi.assert_focus_visible("up") == expected
    assert kodi.log_errors_since(mark) == []


def test_no_results(kodi):
    mark = kodi.log_mark()
    _open(kodi)
    _type(kodi, "The")
    assert kodi.wait_for(f"Integer.IsGreater(Container({MOVIES}).NumItems,0)", LOAD)
    _type(kodi, "zqxjv")
    assert kodi.wait_for(f"Control.IsVisible({NO_RESULTS})", LOAD), "no 'No results' label"
    assert not kodi.cond(f"Control.IsVisible({HINT})")
    for rail in RAILS:
        assert _hidden(kodi, rail), f"rail {rail} shown with no results"
    for key in ("Down", "Right", "Left"):
        kodi.press(key)
        assert kodi.assert_focus_visible(f"{key} on no results") == EDIT
    time.sleep(0.8)
    kodi.screenshot("10-search-no-results")
    assert kodi.log_errors_since(mark) == []


def test_only_later_rail_reached(kodi):
    """Movies and episodes empty, shows not: Down from the field lands on the shows rail."""
    _open(kodi)
    _type(kodi, "Shōgun")  # accented: the xsp value must survive the URL
    assert kodi.wait_for(f"Integer.IsGreater(Container({SHOWS}).NumItems,0)", LOAD)
    assert _labels(kodi, SHOWS, "TVShowTitle") == ["Shōgun"]
    assert _hidden(kodi, MOVIES)
    kodi.press("Down")
    assert kodi.assert_focus_visible("down") == SHOWS
    kodi.press("Up")
    assert kodi.assert_focus_visible("up") == EDIT


@pytest.mark.parametrize("text,expect", [
    pytest.param("Don't", "Don't Look Away", id="apostrophe"),
    pytest.param("Protégé", "The Protégé", id="accented"),
    pytest.param("Gretel & Hansel", "Gretel & Hansel", id="ampersand"),
    pytest.param("[REC]", "[REC]", id="brackets"),
])
def test_special_characters_match(kodi, text, expect):
    mark = kodi.log_mark()
    _open(kodi)
    _type(kodi, text)
    assert kodi.wait_for(f"Integer.IsGreater(Container({MOVIES}).NumItems,0)", LOAD), f"no movie for {text!r}"
    titles = _labels(kodi, MOVIES, "Title")
    assert expect in titles and all(text.lower() in t.lower() for t in titles), titles
    assert kodi.log_errors_since(mark) == []


@pytest.mark.parametrize("text", ['say "hi', "100%", "50%25", "a+b", "x\\y", "#1?"])
def test_special_characters_do_not_break(kodi, text):
    """Quotes, percent signs and other URL/JSON characters give "No results", not errors."""
    mark = kodi.log_mark()
    _open(kodi)
    _type(kodi, text)
    assert kodi.wait_for(f"Control.IsVisible({NO_RESULTS})", LOAD), text
    assert kodi.assert_focus_visible(text) == EDIT
    assert kodi.log_errors_since(mark) == []


def test_result_opens_info(kodi):
    _open(kodi)
    _type(kodi, "Andor")
    assert kodi.wait_for(f"Integer.IsGreater(Container({SHOWS}).NumItems,0)", LOAD)
    kodi.press("Down")
    assert kodi.assert_focus_visible("down") == SHOWS
    time.sleep(1.2)
    kodi.screenshot("10-search-tile-focus")
    kodi.press("Select")
    assert kodi.wait_for("Window.IsActive(12003)", 8), "result did not open Info"
    kodi.press("Back")
    assert kodi.wait_for(f"Window.IsActive({SEARCH})", 8)
    # the query and its results survive the trip
    assert kodi.info(f"Control.GetLabel({EDIT}).index(1)")[f"Control.GetLabel({EDIT}).index(1)"] == "Andor"
    assert _shown(kodi, SHOWS)
    kodi.assert_focus_visible("back from info")


def test_search_field_centred(kodi):
    consts = (ROOT / "xml" / "Constants.xml").read_text()
    left = int(re.search(r'name="search_left">(\d+)<', consts).group(1))
    width = int(re.search(r'name="detail_w">(\d+)<', consts).group(1))
    assert left == (1920 - width) // 2
    assert "<left>search_left</left>" in (ROOT / "xml" / "Custom_1121_Search.xml").read_text()
    _open(kodi)
    kodi.screenshot("p4-search-centred")
