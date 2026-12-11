"""Player OSD (VideoOSD, 12901) and seek bar (DialogSeekBar, 10115) over a real library movie."""
import sys
import time
import xml.etree.ElementTree as ET
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "tools"))

import pytest

import lint
from conftest import Restore, panel_span

ROOT = Path(__file__).resolve().parent.parent
# A local-library movie that plays on this Mac (smb share) and has chapters (16).
MOVIE = "3 from Hell"
START_PERCENT = 20  # away from the black opening frames
PLAY_PAUSE, STOP, SEEK_FOCUS = 602, 603, 87
TRANSPORT, TOOLS = 201, 202
CHAPTERS = 70056
# Ids Estuary's VideoOSD / DialogSeekBar use: Kodi drives 401/403 (GUIDialogSeekBar.cpp); the rest
# are navigation targets and OSDHelpTextVar keys that other files reference.
OSD_IDS = {SEEK_FOCUS, 200, TRANSPORT, TOOLS, 6000, 600, 601, PLAY_PAUSE, STOP, 606, 607, 608, 804,
           70040, 70041, 70042, 70043, 70044, 70045, 70046, 70047, 70048}
SEEKBAR_IDS = {401, 403, 40000}


def _ids(name):
    """Control ids in a window file, including those passed to includes as <param name="id">."""
    tree = ET.parse(ROOT / "xml" / name)
    ids = [e.get("id") for e in tree.iter("control")]
    ids += [e.get("value") for e in tree.iter("param") if e.get("name") == "id"]
    return {int(i) for i in ids if (i or "").isdigit()}


@pytest.fixture(scope="module")
def playing(kodi):
    movies = kodi.rpc("VideoLibrary.GetMovies", {
        "filter": {"field": "title", "operator": "is", "value": MOVIE}})["movies"]
    movieid = movies[0]["movieid"]
    restore = Restore(kodi, movieid)
    try:
        kodi.rpc("Player.Open", {"item": {"movieid": movieid}, "options": {"resume": False}})
        assert kodi.wait_for("Player.HasVideo + Player.Playing + Integer.IsGreater(Player.TimeRemaining,0)", 30), "no playback"
        kodi.rpc("Player.Seek", {"playerid": 1, "value": {"percentage": START_PERCENT}})
        assert kodi.wait_for("Window.IsActive(fullscreenvideo) + !Player.Caching", 15)
        time.sleep(4)  # a real frame on screen, and the seek feedback (HasPerformedSeek(3)) gone
        yield movieid
    finally:
        for _ in range(3):
            if not kodi.cond("System.HasActiveModalDialog"):
                break
            kodi.action("back")
            time.sleep(0.4)
        if kodi.cond("Player.HasMedia"):
            kodi.rpc("Player.Stop", {"playerid": 1})
            kodi.wait_for("!Player.HasMedia", 10)
        time.sleep(1)  # Kodi writes the resume point after the player stops
        restore()
        kodi.rpc("GUI.ActivateWindow", {"window": "home"})
        kodi.wait_for("Window.IsActive(home)", 8)


@pytest.fixture(autouse=True)
def osd_closed(request, kodi):
    """Each live test starts with the OSD closed and the movie running."""
    if "playing" not in request.fixturenames:
        yield
        return
    yield
    for _ in range(3):
        if not kodi.cond("Window.IsActive(videoosd) | System.HasActiveModalDialog"):
            break
        kodi.action("back")
        time.sleep(0.4)
    if kodi.cond("Player.Paused"):
        kodi.action("play")
        kodi.wait_for("!Player.Paused", 3)
    kodi.wait_for("!Window.IsVisible(seekbar)", 6)


def _open_osd(kodi):
    kodi.rpc("Input.ShowOSD")
    assert kodi.wait_for("Window.IsActive(videoosd)", 5), "OSD did not open"
    time.sleep(0.5)  # open animation


def test_osd_passes_strict_lint():
    listed = {l.strip() for l in (ROOT / "tools" / "bespoke.txt").read_text().splitlines()}
    assert {"VideoOSD.xml", "DialogSeekBar.xml"} <= listed
    assert lint.run(ROOT, listed) == []


def test_kodi_control_ids_kept():
    assert OSD_IDS - _ids("VideoOSD.xml") == set()
    assert SEEKBAR_IDS - _ids("DialogSeekBar.xml") == set()


def test_osd_opens_on_play_pause(kodi, playing):
    mark = kodi.log_mark()
    _open_osd(kodi)
    cid = kodi.assert_focus_visible("osd")
    assert cid == PLAY_PAUSE, cid
    assert kodi.cond("Window.IsVisible(seekbar)"), "bar and times are not shown with the OSD"
    kodi.screenshot("09-osd-play-focus")
    assert kodi.log_errors_since(mark) == []


def test_button_row_walk(kodi, playing):
    """Left/right over the row reaches at least six visible buttons; focus never hides."""
    _open_osd(kodi)
    seen = set()
    for key in ["Right"] * 15 + ["Left"] * 30:
        kodi.press(key, wait=0.25)
        seen.add(kodi.assert_focus_visible(f"osd after {key}"))
    assert len(seen) >= 6, seen
    assert {PLAY_PAUSE, STOP, CHAPTERS} <= seen, seen


def test_chapters_button_follows_chapter_count(kodi, playing):
    _open_osd(kodi)
    assert kodi.cond("Integer.IsGreater(Player.ChapterCount,1)")
    assert kodi.cond(f"Control.IsVisible({CHAPTERS})")


def test_subtitles_focus_screenshot(kodi, playing):
    _open_osd(kodi)
    kodi.builtin("SetFocus(70046)")
    assert kodi.wait_for("Control.HasFocus(70046)", 3)
    kodi.assert_focus_visible("subtitles")
    time.sleep(0.4)
    kodi.screenshot("09-osd-subtitles-focus")


def test_select_toggles_pause(kodi, playing):
    _open_osd(kodi)
    kodi.builtin(f"SetFocus({PLAY_PAUSE})")
    assert kodi.wait_for(f"Control.HasFocus({PLAY_PAUSE})", 3)
    kodi.press("Select")
    assert kodi.wait_for("Player.Paused", 3), "Select did not pause"
    time.sleep(0.6)
    kodi.screenshot("09-osd-paused")
    kodi.press("Select")
    assert kodi.wait_for("!Player.Paused", 3), "Select did not resume"


def test_paused_without_osd_shows_bar(kodi, playing):
    kodi.action("pause")
    assert kodi.wait_for("Player.Paused", 3)
    assert kodi.wait_for("Window.IsVisible(seekbar)", 3)
    time.sleep(0.6)
    kodi.screenshot("09-paused")
    kodi.action("play")
    assert kodi.wait_for("!Player.Paused", 3)


def test_stepforward_shows_seekbar(kodi, playing):
    mark = kodi.log_mark()
    kodi.action("stepforward")
    assert kodi.wait_for("Window.IsVisible(seekbar)", 3), "seek bar did not show"
    kodi.action("stepforward")
    time.sleep(0.3)
    kodi.screenshot("09-seekbar")
    assert kodi.log_errors_since(mark) == []


def test_up_focuses_seek_and_steps(kodi, playing):
    _open_osd(kodi)
    kodi.press("Up")
    assert kodi.cond(f"Control.HasFocus({SEEK_FOCUS})")
    kodi.press("Down")
    assert kodi.assert_focus_visible("back on the row") != SEEK_FOCUS


def test_back_closes_osd(kodi, playing):
    _open_osd(kodi)
    kodi.press("Back")
    assert kodi.wait_for("!Window.IsActive(videoosd)", 3), "Back did not close the OSD"
    assert kodi.cond("Window.IsActive(fullscreenvideo) + Player.HasVideo")


def test_osd_settings_slider(kodi, playing):
    """Audio settings from the OSD: slider rows styled by the Task 4 defaults (Volume is first)."""
    mark = kodi.log_mark()
    _open_osd(kodi)
    kodi.builtin("SetFocus(70049)")
    assert kodi.wait_for("Control.HasFocus(70049)", 3)
    kodi.press("Select")
    assert kodi.wait_for("Window.IsActive(osdaudiosettings)", 5), "audio button did not open audio settings"
    time.sleep(0.8)
    kodi.screenshot("09-osd-audio-settings")  # focus on the Volume slider
    kodi.press("Down")
    time.sleep(0.4)
    kodi.screenshot("09-osd-settings-slider")  # focus on Volume amplification, Volume unfocused
    kodi.press("Back")
    assert kodi.wait_for("!Window.IsActive(osdaudiosettings)", 3)
    assert kodi.log_errors_since(mark) == []


def test_osd_settings_menu_fits_its_rows(kodi, playing):
    """The OSD's Settings menu: header and rows in one panel whose top stays at osd_menu_top and which is
    exactly as tall as the rows showing (100 header + rows x row_h + 12, inside the 2px hairline)."""
    mark = kodi.log_mark()
    _open_osd(kodi)
    kodi.builtin("SetFocus(70048)")
    assert kodi.wait_for("Control.HasFocus(70048)", 3)
    kodi.press("Select")
    assert kodi.wait_for("Window.IsActive(1101) + Control.HasFocus(11100)", 5), kodi.focused()
    time.sleep(0.8)
    rows = int(kodi.info("Container(11100).NumItems")["Container(11100).NumItems"])
    assert 3 <= rows <= 9
    top, bottom = panel_span(kodi.screenshot("09-osd-settings-menu"), 1270 / 1920)  # right of any label, clear of the corners
    assert abs(top - 108 / 1080) < 0.01, top
    assert abs((bottom - top) - (108 + 84 * rows) / 1080) < 0.01, (top, bottom, rows)
    kodi.press("Select")  # Audio settings, the first row
    assert kodi.wait_for("Window.IsActive(osdaudiosettings)", 5)
    kodi.press("Back")
    assert kodi.wait_for("!Window.IsActive(osdaudiosettings)", 3)
    kodi.press("Back")
    assert kodi.wait_for("!Window.IsActive(1101)", 3)
    assert kodi.log_errors_since(mark) == []


def test_slider_nib_is_as_tall_as_the_slider():
    """Kodi draws a slider's nib knob_h x control_h / bar_h tall from the bar's top edge
    (GUISliderControl::Process), so the nib is centred on the track only if knob and bar textures are
    equally high; the settings sliders and DialogSlider are then slider_h, the knob's own size."""
    from PIL import Image
    media = ROOT / "media" / "fusion"
    knob, bar = Image.open(media / "slider_knob.png"), Image.open(media / "slider_track.png")
    assert knob.height == bar.height
    consts = {c.get("name"): c.text for c in ET.parse(ROOT / "xml" / "Constants.xml").iter("constant")}
    assert int(consts["slider_h"]) == knob.height
    defaults = ET.parse(ROOT / "xml" / "Defaults.xml")
    for kind in ("slider", "sliderex"):
        d = defaults.find(f".//default[@type='{kind}']")
        for tag in ("texturesliderbar", "texturesliderbardisabled"):
            assert d.find(tag).text == "fusion/slider_track.png", (kind, tag)
        for tag in ("textureslidernib", "textureslidernibfocus", "textureslidernibdisabled"):
            assert d.find(tag).text == "fusion/slider_knob.png", (kind, tag)
    assert defaults.find(".//default[@type='sliderex']/sliderheight").text == "slider_h"
    assert ET.parse(ROOT / "xml" / "DialogSlider.xml").find(".//control[@id='11']/height").text == "slider_h"
