import re
import subprocess
import sys
from pathlib import Path

from PIL import Image

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))
from make_textures import DEFAULT_CARDS, DEFAULT_SMALL, DEFAULTS, ICONS, SETTINGS_ICONS  # noqa: E402
FUSION = ROOT / "media" / "fusion"


def test_generator_is_in_sync():
    r = subprocess.run([sys.executable, str(ROOT / "tools" / "make_textures.py"), "--check"],
                       capture_output=True, text=True)
    assert r.returncode == 0, r.stdout + r.stderr


def test_rounded_rects_are_nine_slice_masks():
    for r in (14, 16, 24, 26):
        im = Image.open(FUSION / f"rr{r}.png").convert("RGBA")
        w, h = im.size
        assert im.getpixel((0, 0))[3] == 0
        assert im.getpixel((w // 2, h // 2)) == (255, 255, 255, 255)
        assert w > 2 * r and h > 2 * r


def test_toggle_and_pill_and_circle():
    assert Image.open(FUSION / "toggle_track.png").size == (84, 50)
    assert Image.open(FUSION / "slider_knob.png").size == (40, 40)
    assert Image.open(FUSION / "circle.png").convert("RGBA").getpixel((0, 0))[3] == 0
    pill = Image.open(FUSION / "pill.png").convert("RGBA")
    assert pill.getpixel((0, 0))[3] == 0 and pill.getpixel((pill.width // 2, pill.height // 2))[3] == 255


def test_focus_glow_frames_the_art():
    """Each focus glow is GLOW_PAD (= glow_pad in Constants.xml) bigger than its art each side: clear in the
    middle (the art shows), a solid edge just inside the art's outline, a halo outside fading to nothing."""
    pad = int(re.search(r'name="glow_pad">(\d+)<', (ROOT / "xml" / "Constants.xml").read_text()).group(1))
    for name, art in (("focus_glow24", 52), ("focus_glow16", 36), ("focus_glow_circle", 208)):
        im = Image.open(FUSION / f"{name}.png")
        assert im.size == (art + 2 * pad, art + 2 * pad), name
        mid = im.width // 2
        alpha = [im.getpixel((mid, y))[3] for y in range(im.height // 2)]
        assert alpha[0] == 0 and alpha[-1] == 0, name  # clear at the canvas edge and over the art
        assert alpha[pad] == 255, name  # the edge
        assert 0 < alpha[pad - 3] < 255, name  # the halo


def test_masks_and_gradients():
    assert Image.open(FUSION / "mask_tile24.png").convert("RGBA").getpixel((0, 0))[3] == 0
    b = Image.open(FUSION / "gradient_bottom.png").convert("RGBA")
    assert b.getpixel((0, b.height - 1))[3] > 200 and b.getpixel((0, 0))[3] == 0
    left = Image.open(FUSION / "gradient_left.png").convert("RGBA")
    assert left.getpixel((0, 0))[3] > 200 and left.getpixel((left.width - 1, 0))[3] == 0


def test_icons_are_64px_white():
    for name in ICONS:
        im = Image.open(FUSION / "icons" / f"{name}.png").convert("RGBA")
        assert im.size == (64, 64), name
        solid = [p for p in im.getdata() if p[3] == 255]
        assert solid and all(p[:3] == (255, 255, 255) for p in solid), name


def test_weather_icons_cover_every_kodi_code():
    # Kodi weather add-ons report FanartCode 0-47 or "na"; the skin's built-in pack needs one PNG each
    from make_textures import WEATHER
    assert set(WEATHER) == {str(c) for c in range(48)} | {"na"}
    for code in WEATHER:
        im = Image.open(FUSION / "weather" / f"{code}.png").convert("RGBA")
        assert im.size == (128, 128)
        assert im.getpixel((0, 0))[3] == 0
        assert im.getchannel("A").getextrema()[1] == 255


def test_watched_state_icons():
    # check (watched), eye-off (unwatched) and partial (a circle with its right half filled, a pie)
    for name in ("check", "eye-off", "partial"):
        assert Image.open(FUSION / "icons" / f"{name}.png").size == (64, 64)
    pie = Image.open(FUSION / "icons" / "partial.png").convert("RGBA")
    assert pie.getpixel((40, 32))[3] == 255  # inside the filled right half
    assert pie.getpixel((24, 32))[3] == 0  # inside the ring, left of the half disc: empty


def test_wordmark_layers_stack():
    # the top bar draws both at the same rect: same size, so the dot cannot drift off the i
    body = Image.open(FUSION / "wordmark.png").convert("RGBA")
    dot = Image.open(FUSION / "wordmark_dot.png").convert("RGBA")
    assert body.size == dot.size and body.height == 2 * 68  # 2x topbar_h
    bx0, _, bx1, _ = body.getchannel("A").getbbox()
    dx0, dy0, dx1, dy1 = dot.getchannel("A").getbbox()
    assert bx0 < dx0 < dx1 < bx1 and dy1 < body.height // 2


def test_addon_icon():
    # Kodi's skin picker icon: the wordmark on an opaque square
    im = Image.open(ROOT / "resources" / "icon.png").convert("RGBA")
    assert im.size == (512, 512) and im.getpixel((0, 0))[3] == 255


def test_default_icons_all_lucide():
    # every Kodi default icon the skin ships is generated (no Estuary glyph left behind), same size as before
    shipped = {p.stem[len("Default"):] for p in (FUSION.parent).glob("Default*.png")}
    assert shipped == set(DEFAULTS)
    for name in DEFAULTS:
        im = Image.open(FUSION.parent / f"Default{name}.png")
        size = DEFAULT_CARDS.get(name) or (DEFAULT_SMALL.get(name, 256),) * 2
        assert im.size == size, name
    # ".." matches the back arrow the tiles and rows draw
    assert DEFAULTS["FolderBack"] == "arrow-left"


def test_settings_tile_icons_all_lucide():
    # every icon the Settings window names is generated, and every generated one is named there
    named = set(re.findall(r"icons/settings/(\w+)\.png", (ROOT / "xml" / "Settings.xml").read_text()))
    shipped = {p.stem for p in (ROOT / "media" / "icons" / "settings").glob("*.png")}
    assert named <= set(SETTINGS_ICONS) == shipped


def test_rating_marks():
    # one-colour masks (tinted grey in XML) cut from tools/assets/rating_logos.png, saved at twice their shown
    # height: IMDb with its letters cut out, the tomato, TMDB; the rotten splat drawn
    heights = {"imdb": 60, "imdb_row": 40, "tmdb": 40, "rt_fresh": 60, "rt_rotten": 60}
    for name, height in heights.items():
        im = Image.open(FUSION / "ratings" / f"{name}.png").convert("RGBA")
        assert im.height == height, name
        assert im.getpixel((0, 0))[3] < 40, name  # rounded / round: transparent corner
        assert {px[:3] for px in im.getdata() if px[3]} == {(255, 255, 255)}, name  # white: a mask
    badge = Image.open(FUSION / "ratings" / "imdb.png").convert("RGBA")
    assert badge.getpixel((6, 30))[3] > 240 and min(badge.getpixel((x, 30))[3] for x in range(20, 60)) < 60  # letters cut out