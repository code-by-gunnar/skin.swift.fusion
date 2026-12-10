import re
import xml.etree.ElementTree as ET
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

SPEC_COLORS = {
    "surface_base": "FF0A0A0B", "surface_group": "FF131314", "surface_control": "FF1A1A1C",
    "surface_raised": "FF232326", "surface_pressed": "FF2C2C30", "surface_focus": "1FFFFFFF",
    "surface_overlay": "80000000", "text_primary": "FFF5F5F7", "text_secondary": "FFB4B4B9",
    "text_tertiary": "FF9A9A9C", "text_on_accent": "FF061212", "text_on_focus": "FF0A0A0B",
    "accent": "FF50D5DA", "accent_light": "FF7AE6EA", "accent_quiet": "FF113435",
    "border_hairline": "1AFFFFFF", "state_warning": "FFE8833A", "state_error": "FFEF6567",
    "ring_track": "4DFFFFFF", "badge_resolution": "FF7E3BB7", "badge_video": "FF3F4C9D",
    "badge_audio": "FF3B3B40", "badge_range": "FF784C28",
}
ROLES = {"title_large": 48, "section": 44, "list_title": 30, "body": 28, "caption": 24, "small": 22,
         "osd_time": 30, "clock": 30}
CONSTANTS = {
    "edge_page": "80", "edge_top": "60", "poster_w": "208", "poster_h": "312", "landscape_w": "448",
    "landscape_h": "252", "tile_gap": "40", "rail_header_gap": "24", "rail_gap": "72", "hero_h": "510",
    "detail_w": "1040", "button_h": "76", "chip_h": "56", "row_h": "84", "bar_h": "5",
    "topbar_h": "68", "grid_columns": "7",
}
HEX8 = re.compile(r"^[0-9A-Fa-f]{8}$")
COLOR_TAG = re.compile(r"<(?:\w*color|colordiffuse)>\s*([^<$]+?)\s*<", re.I)
COLOR_ATTR = re.compile(r'colordiffuse="([^"$]+)"')
COLOR_INLINE = re.compile(r"\[COLOR ([^\]$]+)\]")
FONT_TAG = re.compile(r"<font>\s*([^<$]+?)\s*</font>")
FONT_PARAM = re.compile(r'<param name="font"(?: value="([^"$]+)"\s*/>|>\s*([^<$]+?)\s*</param>)')


def _xml_texts():
    return [(p, p.read_text(encoding="utf-8")) for p in sorted((ROOT / "xml").glob("*.xml"))]


def _colors():
    return {c.get("name"): c.text.strip() for c in ET.parse(ROOT / "colors" / "defaults.xml").getroot()}


def _default_fontset():
    sets = ET.parse(ROOT / "xml" / "Font.xml").getroot().findall("fontset")
    return next(s for s in sets if s.get("id") == "Default")


def test_spec_colors_exact():
    colors = _colors()
    for name, value in SPEC_COLORS.items():
        assert colors.get(name) == value, name


def test_no_other_color_theme_files():
    assert [p.name for p in (ROOT / "colors").glob("*.xml")] == ["defaults.xml"]
    assert not (ROOT / "themes").exists()


def test_every_used_color_defined():
    colors = _colors()
    missing = set()
    for p, text in _xml_texts():
        for rx in (COLOR_TAG, COLOR_ATTR, COLOR_INLINE):
            for name in rx.findall(text):
                if name and not HEX8.match(name) and name not in colors:
                    missing.add((p.name, name))
    assert not missing, sorted(missing)


def test_font_roles():
    fonts = {f.findtext("name"): f for f in _default_fontset().findall("font")}
    for role, size in ROLES.items():
        assert int(fonts[role].findtext("size")) == size, role
    for f in fonts.values():
        fn = f.findtext("filename")
        assert fn.startswith("Inter-") and (ROOT / "fonts" / fn).is_file(), fn
    assert (ROOT / "fonts" / "OFL.txt").is_file()
    for w in ("Regular", "Medium", "SemiBold", "Bold"):
        assert (ROOT / "fonts" / f"Inter-{w}.ttf").is_file()


def test_every_used_font_defined():
    names = {f.findtext("name") for f in _default_fontset().findall("font")}
    used = set()
    for p, text in _xml_texts():
        if p.name == "Font.xml":
            continue
        for m in FONT_TAG.findall(text):
            used.add((p.name, m))
        for a, b in FONT_PARAM.findall(text):
            used.add((p.name, a or b))
    assert not {u for u in used if u[1] not in names}


def test_every_fontset_has_same_names():
    sets = ET.parse(ROOT / "xml" / "Font.xml").getroot().findall("fontset")
    ref = {f.findtext("name") for f in _default_fontset().findall("font")}
    for s in sets:
        assert {f.findtext("name") for f in s.findall("font")} == ref, s.get("id")


def test_constants_defined_and_included():
    root = ET.parse(ROOT / "xml" / "Constants.xml").getroot()
    got = {c.get("name"): c.text.strip() for c in root.iter("constant")}
    for k, v in CONSTANTS.items():
        assert got.get(k) == v, k
    assert 'file="Constants.xml"' in (ROOT / "xml" / "Includes.xml").read_text()
