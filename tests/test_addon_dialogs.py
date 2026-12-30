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
    """Dialog buttons default to button_h (Includes_Buttons.xml); the settings columns keep that height."""
    buttons = (XML / "Includes_Buttons.xml").read_text()
    default = buttons[buttons.index('<include name="DefaultDialogButton">'):]
    assert '<param name="height">button_h</param>' in default[:default.index("<definition>")]
    for name in ("DialogAddonSettings", "DialogSettings"):
        text = (XML / f"{name}.xml").read_text()
        col = text[text.index('<control type="grouplist" id="9000">'):text.index('id="60"')]
        assert col.count('content="DefaultDialogButton"') == 3, name
        assert not re.findall(r'<param name="height" value="([^"]+)"', col), name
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
    assert kodi.wait_for("Window.IsActive(home)", 8)  # else it lands in the middle of the next test
    assert kodi.log_errors_since(mark) == []


def _constants():
    text = (XML / "Constants.xml").read_text() + (XML / "Includes.xml").read_text()
    return {k: int(v) for k, v in re.findall(r'<constant name="(\w+)">(-?\d+)</constant>', text)}


def test_number_pad_buttons_fit_beside_the_keys():
    """Backspace and Done sit right of the key circles (x 50-330, y 260-640), inside the panel, with
    upright text: they used to be rotated 223 px tiles overlapping the keys and the panel's bottom."""
    c = _constants()
    text = (XML / "DialogNumeric.xml").read_text()
    assert "<angle>" not in text
    assert c["numpad_side_left"] >= 330 + 20
    assert c["numpad_side_left"] + c["numpad_side_w"] <= c["numpad_w"] - 20
    assert 2 * c["numpad_button_h"] + c["numpad_side_gap"] == c["numpad_side_h"]
    assert c["numpad_side_top"] + c["numpad_side_h"] <= 660 - 20  # the panel is 660 high
    assert text.count("<height>numpad_button_h</height>") == 2


def test_keyboard_side_buttons_fit_their_column():
    """OK, Cancel, layout, IP address and symbols: five dialog buttons that fit the column's height."""
    c = _constants()
    text = (XML / "DialogKeyboard.xml").read_text()
    column = text[text.index('<control type="grouplist" id="95200">'):]
    column = column[:column.index('<control type="panel" id="9010">')]
    assert column.count('<param name="height" value="kb_button_h" />') == 5
    gap = c["dialogbuttons_itemgap"]
    height = int(re.search(r"<height>(\d+)</height>", column).group(1))
    assert 5 * c["kb_button_h"] + 4 * gap <= height
    assert "frame/osdfade.png" not in text  # a solid backdrop: the title and field never sit over Home


def test_addon_windows_fusion_style_keep_kodis_controls():
    """Programs and Add-ons are Fusion screens (top bar, title, card / row views) and keep every control
    Estuary's side menu offered: Kodi's sort (3) and view (2), and on Add-ons its hide foreign (7),
    hide incompatible (8), check for updates (9) and settings (5) buttons."""
    for name in ("MyPrograms", "AddonBrowser"):
        text = (XML / f"{name}.xml").read_text()
        assert '<include content="FusionTopBar">' in text and "<views>520,50</views>" in text, name
        assert '<include content="FusionWindowTitle">' in text, name
        for kodi_id in ("3", "2"):
            assert f'<param name="id" value="{kodi_id}" />' in text, (name, kodi_id)
    addons = (XML / "AddonBrowser.xml").read_text()
    for kodi_id in ("7", "8"):
        assert f'<param name="id" value="{kodi_id}" />' in addons
    for kodi_id in ("9", "5"):
        assert f'<control type="button" id="{kodi_id}">' in addons
    # the four add-on buttons have a row of their own under the title (9050), so a long title, item count
    # and "Last updated" date never run into them; sort and view stay on the title row (9051)
    actions = addons.split('<control type="grouplist" id="9050">')[1].split("</control>\n\t\t\t</control>")[0]
    assert "<top>addon_actions_top</top>" in actions
    assert all(f'value="{i}"' in actions or f'id="{i}"' in actions for i in ("7", "8", "9", "5"))
    assert 'value="3"' not in actions and 'value="2"' not in actions
    programs = (XML / "MyPrograms.xml").read_text()
    assert "Addon.OpenSettings($INFO[Container.PluginName])" in programs
    assert "addons://more/executable/" in programs


def test_programs_header_chips_take_focus(kodi):
    """Every chip in the Programs header has an id: Kodi cannot move focus to a control without one, and
    focus got stuck on "Get more..." (id 0) with Sort and View out of reach."""
    kodi.rpc("GUI.ActivateWindow", {"window": "programs", "parameters": ["addons://sources/executable/", "return"]})
    assert kodi.wait_for("Window.IsActive(programs) + !Container.IsUpdating", 10)
    time.sleep(1)
    kodi.builtin("SetFocus(9062)")
    assert kodi.wait_for("Control.HasFocus(9062)", 3)
    seen = [kodi.focused()]
    for key in ("Right",) * 3 + ("Left",) * 5:
        kodi.press(key)
        seen.append(kodi.focused())
    ids = [s[0] for s in seen]
    assert 0 not in ids and {2, 3, 9062} <= set(ids), seen
    kodi.rpc("GUI.ActivateWindow", {"window": "home"})
    assert kodi.wait_for("Window.IsActive(home)", 8)
