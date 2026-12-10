import subprocess
import sys
from pathlib import Path

from PIL import Image

ROOT = Path(__file__).resolve().parent.parent
FUSION = ROOT / "media" / "fusion"
ICONS = ["play", "pause", "rotate-ccw", "rotate-cw", "skip-forward", "skip-back", "subtitles", "audio-lines",
         "list", "settings", "bookmark", "film", "circle-check", "ellipsis", "search", "power", "star",
         "chevron-down"]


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
    assert Image.open(FUSION / "toggle_knob.png").size == (40, 40)
    assert Image.open(FUSION / "circle.png").convert("RGBA").getpixel((0, 0))[3] == 0
    pill = Image.open(FUSION / "pill.png").convert("RGBA")
    assert pill.getpixel((0, 0))[3] == 0 and pill.getpixel((pill.width // 2, pill.height // 2))[3] == 255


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
