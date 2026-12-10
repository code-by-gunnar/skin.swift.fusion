import re
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
XML = ROOT / "xml"


def _control(text: str, tag_open: str) -> str:
    """Body of the first control whose opening tag contains tag_open."""
    start = text.index(tag_open)
    return text[start:text.index("</control>", start)]


def test_settings_button_column_uses_button_h():
    for name in ("DialogAddonSettings", "DialogSettings"):
        text = (XML / f"{name}.xml").read_text()
        col = text[text.index('<control type="grouplist" id="9000">'):text.index('id="60"')]
        heights = re.findall(r'<param name="height" value="([^"]+)"', col)
        assert heights == ["button_h"] * 3, name
        assert "<itemgap>12</itemgap>" in col, name


def test_category_buttons_use_inherited_focus_states():
    text = (XML / "DialogAddonSettings.xml").read_text()
    cat = _control(text, '<control type="button" id="10">')
    assert "fusion/category_selected.png" in cat and "<texturefocus" in cat
    assert "<textcolor>text_secondary</textcolor>" in cat
    for name in ("DialogAddonSettings", "DialogSettings"):
        assert "<include>DialogBackdrop</include>" in (XML / f"{name}.xml").read_text()
    assert "<focusedcolor>text_primary</focusedcolor>" in cat  # never dark text on the selected row
    assert "<selectedcolor>text_primary</selectedcolor>" in cat
    assert "<height>64</height>" in cat


def test_addon_settings_columns_do_not_overlap():
    # categories x 40-380, settings panel 410-1470, buttons 1500-1780: each column ends before the next starts
    text = (XML / "DialogAddonSettings.xml").read_text()
    cats = _control(text, '<control type="grouplist" id="3">')
    btns = _control(text, '<control type="grouplist" id="9000">')
    assert "<left>40</left>" in cats and "<width>340</width>" in cats
    assert "<left>410</left>" in text and "<width>1060</width>" in text
    assert "<left>1500</left>" in btns and "<width>280</width>" in btns


def test_info_dialog_buttons_have_real_gaps():
    # Estuary's negative itemgaps assumed padded button textures; Fusion's rr16 has no padding, so they overlapped
    for name in ("DialogAddonInfo", "DialogMusicInfo", "DialogPVRInfo"):
        row = _control((XML / f"{name}.xml").read_text(), '<control type="grouplist" id="9000">')
        assert "<itemgap>info_button_gap</itemgap>" in row, name


def test_addon_description_focus_keeps_text_readable():
    card = _control((XML / "DialogAddonInfo.xml").read_text(), '<control type="button" id="5000">')
    assert 'colordiffuse="surface_focus"' in card and "focus_fill" not in card


def test_weather_summary_focus_keeps_text_readable():
    text = (XML / "MyWeather.xml").read_text()
    card = _control(text, '<control type="button" id="20">')
    # white focus_fill would hide the white labels drawn over the card
    assert 'colordiffuse="surface_focus"' in card and "focus_fill" not in card


def test_gismeteo_settings_opens_renders_and_closes(kodi):
    mark = kodi.log_mark()
    kodi.builtin("Addon.OpenSettings(weather.gismeteo)")
    assert kodi.wait_for("Window.IsActive(addonsettings)", 8), "add-on settings did not open"
    time.sleep(0.8)
    for cid in (28, 29, 30):
        assert kodi.cond(f"Control.IsVisible({cid})"), f"button {cid} hidden"
    kodi.builtin("SetFocus(3,1,absolute)")
    time.sleep(0.4)
    kodi.screenshot("p2-gismeteo-settings")
    kodi.builtin("SetFocus(28)")
    assert kodi.wait_for("Control.HasFocus(28)", 3)
    kodi.screenshot("p2-gismeteo-ok-focus")
    kodi.press("Back")
    assert kodi.wait_for("!Window.IsActive(addonsettings)", 6), "Back did not close add-on settings"
    assert kodi.log_errors_since(mark) == []


def test_weather_summary_card_focus(kodi):
    mark = kodi.log_mark()
    kodi.builtin("ActivateWindow(Weather)")
    assert kodi.wait_for("Window.IsActive(weather)", 8)
    time.sleep(1.5)
    kodi.screenshot("p2-weather")
    kodi.builtin("SetFocus(20)")
    assert kodi.wait_for("Control.HasFocus(20)", 3)
    kodi.screenshot("p2-weather-focus")
    kodi.builtin("ActivateWindow(home)")
    assert kodi.log_errors_since(mark) == []
