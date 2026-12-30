#!/usr/bin/env python3
"""Generate media/fusion/*.png: white/alpha masks (tinted in XML via colordiffuse), 64px Lucide icons and
the top-bar wordmark and the built-in weather icon pack (128px Lucide weather glyphs, one per Kodi weather code).

Deterministic. `--check` exits 1 if regenerating would change any file instead of writing.
Needs Pillow and resvg-py (see .venv).
"""
import io
import math
import re
import sys
from pathlib import Path

import resvg_py
from PIL import Image, ImageChops, ImageDraw, ImageFilter, ImageFont

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "media" / "fusion"
COLORS = ROOT / "colors" / "defaults.xml"
LUCIDE = Path(__file__).resolve().parent / "lucide"
SS = 4  # supersampling factor
TRACK_W, TRACK_H, KNOB = 84, 50, 40  # toggle geometry (toggle_track, toggle_on/off; KNOB also sizes slider_knob)
SLIDER_TRACK = 12  # slider_track.png: thickness of the track inside its KNOB-high canvas
SLIDER_RING = 3  # slider_knob.png: dark ring round the white knob
GLOW_PAD = 16  # focus_glow*.png: room round the art for the glow; = glow_pad in xml/Constants.xml
GLOW_EDGE = 3  # focus_glow*.png: the solid edge, inside the art's outline
GLOW_BLUR = 6  # focus_glow*.png: Gaussian radius of the halo
GLOW_ALPHA = 230  # focus_glow*.png: halo strength next to the art (0-255)
ICONS = ["play", "pause", "rotate-ccw", "rotate-cw", "skip-forward", "skip-back", "subtitles", "audio-lines",
         "list", "settings", "bookmark", "film", "circle-check", "ellipsis", "search", "power", "star",
         "chevron-down", "headphones", "puzzle", "image", "tv", "cloud-sun", "folder", "arrow-left",
         # player OSD
         "square", "rewind", "fast-forward", "info", "house", "list-video", "calendar-days", "circle-dot", "text",
         "glasses", "app-window",
         # watched state: watched, unwatched (partly watched is `partial`, drawn in build())
         "check", "eye-off"]
# Kodi's default icons (media/Default<Name>.png: folders, "..", genres, sources, add-on types...), loaded by
# file name wherever an item has no art: one Lucide glyph each, in place of Estuary's filled ones.
DEFAULTS = {
    "Actor": "user-round", "ActorSolid": "user-round", "AddSource": "folder-plus", "Addon": "puzzle",
    "AddonAlbumInfo": "disc-album", "AddonArtistInfo": "mic-vocal", "AddonAudioDSP": "audio-waveform",
    "AddonAudioDecoder": "file-audio", "AddonAudioEncoder": "audio-lines", "AddonContextItem": "menu",
    "AddonFont": "type", "AddonGame": "gamepad-2", "AddonHelper": "wrench", "AddonImageDecoder": "file-image",
    "AddonImages": "images", "AddonInfoLibrary": "library", "AddonInfoProvider": "database",
    "AddonInputstream": "cable", "AddonLanguage": "languages", "AddonLibrary": "library-big",
    "AddonLookAndFeel": "palette", "AddonLyrics": "text-quote", "AddonMovieInfo": "clapperboard",
    "AddonMusic": "music", "AddonMusicVideoInfo": "monitor-play", "AddonNone": "circle-slash",
    "AddonPVRClient": "radio-tower", "AddonPeripheral": "joystick", "AddonPicture": "image",
    "AddonProgram": "app-window", "AddonRepository": "package", "AddonScreensaver": "monitor",
    "AddonService": "cog", "AddonSkin": "paintbrush", "AddonSubtitles": "subtitles", "AddonTvInfo": "tv",
    "AddonUISounds": "volume-2", "AddonVfs": "hard-drive", "AddonVideo": "film",
    "AddonVisualization": "audio-waveform", "AddonWeather": "cloud-sun", "AddonWebSkin": "globe",
    "AddonsInstalled": "package-check", "AddonsRecentlyUpdated": "history", "AddonsRepo": "package",
    "AddonsSearch": "search", "AddonsUpdates": "refresh-cw", "AddonsZip": "file-archive",
    "AlbumCover": "disc-3", "Artist": "mic-vocal", "Audio": "music", "AudioDSP": "audio-waveform",
    "BackBanner": "arrow-left", "Bluray": "disc", "CDDA": "disc-2", "Country": "earth", "DVDEmpty": "disc",
    "DVDFull": "disc-3", "DVDRom": "disc", "Director": "megaphone", "ExtensionInfo": "info",
    "Favourites": "heart", "File": "file", "Folder": "folder", "FolderBack": "arrow-left",
    "FolderBackPoster": "arrow-left", "FolderBackSquare": "arrow-left", "FolderSquare": "folder",
    "Genre": "drama", "HardDisk": "hard-drive", "IconError": "circle-x", "IconInfo": "info",
    "IconWarning": "triangle-alert", "InProgressShows": "circle-play", "MimetypeInfo": "file-text",
    "MovieTitle": "clapperboard", "Movies": "film", "MusicAlbums": "disc-3", "MusicArtists": "mic-vocal",
    "MusicCompilations": "library", "MusicGenres": "guitar", "MusicPlaylists": "list-music",
    "MusicRecentlyAdded": "list-plus", "MusicRecentlyPlayed": "history", "MusicRoles": "users",
    "MusicSearch": "search", "MusicSongs": "music", "MusicSources": "folder-open", "MusicTop100": "trophy",
    "MusicTop100Albums": "trophy", "MusicTop100Songs": "trophy", "MusicVideoTitle": "monitor-play",
    "MusicVideos": "monitor-play", "MusicYears": "calendar-days", "Network": "network", "NoPreview": "image",
    "PVRChannels": "tv", "PVRGuide": "calendar-range", "PVRRecordings": "circle-dot", "PVRSearch": "search",
    "PVRTimerRules": "list-checks", "PVRTimers": "alarm-clock", "PartyMode": "party-popper",
    "Picture": "image", "Playlist": "list-video", "Program": "app-window", "RecentlyAddedEpisodes": "tv",
    "RecentlyAddedMovies": "film", "RecentlyAddedMusicVideos": "monitor-play", "RemovableDisk": "usb",
    "Script": "file-code", "Sets": "layers", "Studios": "building-2", "TVShowTitle": "tv", "TVShows": "tv",
    "Tags": "tags", "User": "circle-user", "VCD": "disc", "Video": "film", "VideoCover": "film",
    "VideoDeleted": "trash-2", "VideoPlaylists": "list-video", "VideoVersions": "copy", "Year": "calendar-days",
}
# The Settings window's tiles (media/icons/settings/<name>.png, set in Settings.xml): Lucide in place of Estuary's
SETTINGS_ICONS = {"filemanager": "folder", "addons": "puzzle", "sysinfo": "info", "eventlog": "scroll-text",
                  "player": "monitor-play", "media": "library", "livetv": "tv", "network": "server",
                  "games": "gamepad-2", "interface": "pencil-ruler", "profiles": "users", "system": "settings",
                  "libreelec": "cpu", "skin": "paintbrush"}
# Placeholder cards (an item without art in a poster, square or banner slot): the glyph on surface_control
DEFAULT_CARDS = {"ActorSolid": (256, 392), "FolderBackPoster": (256, 392), "Video": (256, 392),
                 "VideoCover": (256, 392), "Audio": (256, 256), "FolderSquare": (256, 256),
                 "FolderBackSquare": (256, 256), "BackBanner": (758, 140), "NoPreview": (385, 220)}
DEFAULT_SMALL = {"IconError": 110, "IconInfo": 110, "IconWarning": 110, "AudioDSP": 128}  # others 256


# Kodi weather code (FanartCode 0-47, "na") -> Lucide glyph: the skin's built-in weather icon pack
WEATHER = {
    "0": "tornado", "1": "cloud-rain-wind", "2": "cloud-rain-wind", "3": "cloud-lightning", "4": "cloud-lightning",
    "5": "cloud-snow", "6": "cloud-hail", "7": "cloud-snow", "8": "cloud-drizzle", "9": "cloud-drizzle",
    "10": "cloud-rain", "11": "cloud-rain", "12": "cloud-rain", "13": "snowflake", "14": "cloud-snow",
    "15": "cloud-snow", "16": "snowflake", "17": "cloud-hail", "18": "cloud-hail", "19": "haze",
    "20": "cloud-fog", "21": "haze", "22": "haze", "23": "wind", "24": "wind",
    "25": "thermometer-snowflake", "26": "cloudy", "27": "cloud", "28": "cloud", "29": "cloud-moon",
    "30": "cloud-sun", "31": "moon", "32": "sun", "33": "moon", "34": "sun",
    "35": "cloud-hail", "36": "thermometer-sun", "37": "cloud-lightning", "38": "cloud-lightning",
    "39": "cloud-sun-rain", "40": "cloud-rain", "41": "snowflake", "42": "cloud-snow", "43": "snowflake",
    "44": "cloud-sun", "45": "cloud-moon-rain", "46": "cloud-snow", "47": "cloud-lightning", "na": "cloud-off",
}


def png(im: Image.Image) -> bytes:
    buf = io.BytesIO()
    im.save(buf, "PNG")
    return buf.getvalue()


def rounded(w: int, h: int, r: float) -> Image.Image:
    """White rounded rectangle on transparent, antialiased by 4x supersampling."""
    big = Image.new("L", (w * SS, h * SS), 0)
    ImageDraw.Draw(big).rounded_rectangle((0, 0, w * SS - 1, h * SS - 1), round(r * SS), fill=255)
    alpha = big.resize((w, h), Image.LANCZOS)
    im = Image.new("RGBA", (w, h), (255, 255, 255, 0))
    im.putalpha(alpha)
    return im


def inverse(im: Image.Image) -> Image.Image:
    """White where `im` is transparent: the outside of a rounded shape."""
    out = Image.new("RGBA", im.size, (255, 255, 255, 0))
    out.putalpha(im.getchannel("A").point(lambda a: 255 - a))
    return out


def outline(w: int, h: int, r: float, width: int, inner_r: float) -> Image.Image:
    """A rounded ring: rounded(w, h, r) minus rounded(w - 2 width, h - 2 width, inner_r) inset by width."""
    ring = rounded(w, h, r)
    hole = Image.new("L", (w, h), 0)
    hole.paste(rounded(w - 2 * width, h - 2 * width, inner_r).getchannel("A"), (width, width))
    ring.putalpha(ImageChops.subtract(ring.getchannel("A"), hole))
    return ring


def focus_glow(w: int, h: int, r: float) -> Image.Image:
    """Focus mark for art w x h with corner radius r, on a canvas GLOW_PAD bigger each side: a GLOW_EDGE edge
    just inside the art's outline and a soft halo outside it, nothing over the rest of the art. White:
    tint it with colordiffuse. Small canvases are 9-slice textures: border = GLOW_PAD + r."""
    cw, ch = w + 2 * GLOW_PAD, h + 2 * GLOW_PAD
    shape = Image.new("L", (cw, ch), 0)
    shape.paste(rounded(w, h, r).getchannel("A"), (GLOW_PAD, GLOW_PAD))
    halo = shape.filter(ImageFilter.GaussianBlur(GLOW_BLUR)).point(lambda a: a * GLOW_ALPHA // 255)
    halo = ImageChops.subtract(halo, shape)
    edge = Image.new("L", (cw, ch), 0)
    edge.paste(outline(w, h, r, GLOW_EDGE, r - GLOW_EDGE).getchannel("A"), (GLOW_PAD, GLOW_PAD))
    im = Image.new("RGBA", (cw, ch), (255, 255, 255, 0))
    im.putalpha(ImageChops.lighter(halo, edge))
    return im


def ramp(w: int, h: int, vertical: bool) -> Image.Image:
    """White scrim mask (tint with colordiffuse, e.g. surface_base): opaque at the bottom (vertical)
    or left edge, eased to transparent. White so the tint is exact; a black ramp stays black."""
    n = h if vertical else w
    im = Image.new("RGBA", (w, h), (255, 255, 255, 0))
    px = im.load()
    for i in range(n):
        t = i / (n - 1) if vertical else 1 - i / (n - 1)  # 0 transparent .. 1 opaque
        a = round(255 * t * t * (3 - 2 * t))  # smoothstep
        for j in range(w if vertical else h):
            px[(j, i) if vertical else (i, j)] = (255, 255, 255, a)
    return im


def text_fade(w: int = 400, h: int = 60, solid: int = 300, right: int = 80, feather: int = 12) -> Image.Image:
    """Fades out the end of a cut text line: clear to opaque over `solid` px, then soft on the right, top and
    bottom edges, so no box shows where it lies over artwork."""
    def smooth(t: float) -> float:
        t = max(0.0, min(1.0, t))
        return t * t * (3 - 2 * t)

    across = [min(smooth(x / solid), smooth((w - 1 - x) / right)) for x in range(w)]
    down = [min(smooth(y / feather), smooth((h - 1 - y) / feather)) for y in range(h)]
    alpha = Image.new("L", (w, h))
    alpha.putdata([round(255 * a * d) for d in down for a in across])
    im = Image.new("RGBA", (w, h), (255, 255, 255, 0))
    im.putalpha(alpha)
    return im


def token(name: str) -> tuple[int, int, int]:
    """RGB of a color from colors/defaults.xml (single source of truth for the toggle state textures)."""
    hex8 = re.search(rf'<color name="{name}">([0-9A-Fa-f]{{8}})</color>', COLORS.read_text()).group(1)
    return tuple(int(hex8[i:i + 2], 16) for i in (2, 4, 6))


def toggle(on: bool) -> Image.Image:
    """Kodi radiobuttons draw one texture per state, so track and knob are composed here:
    accent track (on) or surface_raised track (off), white knob. 120x76 = default radiowidth/height."""
    cw, ch = 120, 76
    ox, oy = (cw - TRACK_W) // 2, (ch - TRACK_H) // 2
    canvas = Image.new("RGBA", (cw, ch), (0, 0, 0, 0))
    track = rounded(TRACK_W, TRACK_H, TRACK_H / 2)
    tint = Image.new("RGBA", track.size, token("accent" if on else "surface_raised") + (255,))
    canvas.paste(tint, (ox, oy), track)
    pad = (TRACK_H - KNOB) // 2
    knob_x = ox + (TRACK_W - KNOB - pad if on else pad)
    canvas.alpha_composite(rounded(KNOB, KNOB, KNOB / 2), (knob_x, oy + pad))
    return canvas


def slider_knob() -> Image.Image:
    """Slider nib: a white knob in a SLIDER_RING ring of surface_raised, so it shows on a dark row and on
    a focused (white) row alike. Kodi's settings sliders keep the unfocused nib on a focused row."""
    knob = Image.new("RGBA", (KNOB, KNOB), (0, 0, 0, 0))
    knob.paste(Image.new("RGBA", knob.size, token("surface_raised") + (255,)), (0, 0), rounded(KNOB, KNOB, KNOB / 2))
    inner = KNOB - 2 * SLIDER_RING
    knob.alpha_composite(rounded(inner, inner, inner / 2), (SLIDER_RING, SLIDER_RING))
    return knob


def icon(name: str, size: int = 64, svg: str | None = None) -> Image.Image:
    svg = (svg or (LUCIDE / f"{name}.svg").read_text()).replace("currentColor", "#ffffff")
    data = resvg_py.svg_to_bytes(svg_string=svg, width=size, height=size)
    return Image.open(io.BytesIO(bytes(data))).convert("RGBA")


def default_icon(name: str) -> Image.Image:
    glyph = DEFAULTS[name]
    if name in DEFAULT_CARDS:
        w, h = DEFAULT_CARDS[name]
        card = Image.new("RGBA", (w, h), token("surface_control") + (255,))
        g = round(min(w, h) * 0.42)
        mark = icon(glyph, g)
        mark = Image.merge("RGBA", (*[Image.new("L", mark.size, v) for v in token("text_tertiary")], mark.getchannel("A")))
        card.alpha_composite(mark, ((w - g) // 2, (h - g) // 2))
        return card
    size = DEFAULT_SMALL.get(name, 256)
    g = round(size * 13 / 16)  # Lucide's own 2/24 margin keeps the drawn glyph near Estuary's size
    canvas = Image.new("RGBA", (size, size), (255, 255, 255, 0))
    mark = icon(glyph, g)
    if name == "IconError":  # Kodi's error notification icon is the one coloured default
        mark = Image.merge("RGBA", (*[Image.new("L", mark.size, v) for v in token("state_error")], mark.getchannel("A")))
    canvas.alpha_composite(mark, ((size - g) // 2, (size - g) // 2))
    return canvas


# Rating marks (media/fusion/ratings): where a score comes from, as one-colour masks tinted in XML. Cut from
# the owner's greyscale logo sheet (tools/assets/rating_logos.png: IMDb, tomato, TMDB side by side) and saved
# at twice the size they are shown, so Kodi shrinks them only 2x and they stay sharp. Rotten Tomatoes'
# rotten splat is not on the sheet: drawn here.
RATING_SHEET = Path(__file__).resolve().parent / "assets" / "rating_logos.png"
RATING_COLUMNS = {"imdb": (60, 760), "tomato": (830, 1320), "tmdb": (1370, 2130)}  # x ranges on the sheet


def sheet_mark(name: str, height: int) -> Image.Image:
    """One logo off the sheet as a white mask `height` px high. IMDb's grey box is the mark and its dark
    letters are cut out of it; the tomato and TMDB are solid shapes."""
    sheet = Image.open(RATING_SHEET).convert("RGBA")
    x0, x1 = RATING_COLUMNS[name]
    logo = sheet.crop((x0, 0, x1, sheet.height))
    logo = logo.crop(logo.getchannel("A").point(lambda a: 255 if a > 128 else 0).getbbox())
    alpha = logo.getchannel("A")
    if name == "imdb":  # letters (dark, ~35) out, box (grey, ~150) in, a ramp between for clean edges
        box = logo.convert("L").point(lambda v: max(0, min(255, round((v - 60) * 255 / 70))))
        alpha = ImageChops.multiply(alpha, box)
    width = round(logo.width * height / logo.height)
    mark = Image.new("RGBA", (width, height), (255, 255, 255, 0))
    mark.putalpha(alpha.resize((width, height), Image.LANCZOS))
    return mark


def rotten_splat(height: int) -> Image.Image:
    n = height * SS
    big = Image.new("L", (n, n), 0)
    blob = []
    for i in range(24):  # a round body with alternating bumps
        r = n * (0.46 if i % 2 == 0 else 0.36) * (0.92 if i % 6 == 3 else 1)
        a = 2 * math.pi * i / 24
        blob.append((n / 2 + r * math.cos(a), n / 2 + r * math.sin(a)))
    ImageDraw.Draw(big).polygon(blob, fill=255)
    mark = Image.new("RGBA", (height, height), (255, 255, 255, 0))
    mark.putalpha(big.resize((height, height), Image.LANCZOS))
    return mark


def wordmark(scale: int = 2) -> tuple[Image.Image, Image.Image]:
    """Top-bar wordmark "fusion" as two same-size white masks, stacked in XML: the word with a dotless i
    (tinted text_primary) and the i's dot alone (tinted accent). Drawn at `scale` x the top bar: 44 px Inter
    Bold (the section font) in a canvas topbar_h high, ink centred vertically; 2x for the top bar. The dot is a circle bigger than Inter's
    own tittle, centred on the stem with a small gap, so it rises just above the f."""
    size, h, d, gap = 44 * scale, 68 * scale, 9 * scale, 2.5 * scale  # d, gap: dot diameter, gap above the stem
    font = ImageFont.truetype(str(ROOT / "fonts" / "Inter-Bold.ttf"), size * SS)
    stem = font.getbbox("\u0131")  # dotless i
    dot_box = (font.getlength("fus") + (stem[0] + stem[2] - d * SS) / 2, stem[1] - (gap + d) * SS)
    word = "fus\u0131on"
    left, top, right, bottom = font.getbbox(word)
    top = min(top, dot_box[1])
    w = (right - left) // SS + 4 * scale // 2
    ox, oy = scale * SS - left, (h * SS - (bottom - top)) // 2 - top
    body, dot = Image.new("L", (w * SS, h * SS), 0), Image.new("L", (w * SS, h * SS), 0)
    ImageDraw.Draw(body).text((ox, oy), word, font=font, fill=255)
    x, y = ox + dot_box[0], oy + dot_box[1]
    ImageDraw.Draw(dot).ellipse((x, y, x + d * SS, y + d * SS), fill=255)

    def mask(big: Image.Image) -> Image.Image:
        im = Image.new("RGBA", (w, h), (255, 255, 255, 0))
        im.putalpha(big.resize((w, h), Image.LANCZOS))
        return im
    return mask(body), mask(dot)


def addon_icon() -> Image.Image:
    """resources/icon.png, Kodi's skin picker: the wordmark centred on surface_base, colours baked in."""
    body, dot = wordmark(3)
    im = Image.new("RGBA", (512, 512), token("surface_base") + (255,))
    at = ((512 - body.width) // 2, (512 - body.height) // 2)
    for mask, color in ((body, "text_primary"), (dot, "accent")):
        im.paste(Image.new("RGBA", mask.size, token(color) + (255,)), at, mask)
    return im


def build() -> dict[Path, bytes]:
    files: dict[Path, Image.Image] = {}
    for r in (14, 16, 24, 26):
        files[OUT / f"rr{r}.png"] = rounded(4 * r, 4 * r, r)
    # The context menu's button template is cloned by Kodi, and Kodi deletes the clones without
    # releasing their textures (GUIDialogContextMenu), so the template's focus texture leaks until the
    # next skin unload logs "Having to cleanup texture". A file of its own (an rr16 copy) keeps that
    # Kodi warning, which tools/kodi.py ignores, from masking a real leak of rr16.
    files[OUT / "menu_focus.png"] = rounded(64, 64, 16)
    # selected category row: translucent surface_focus fill plus a short accent bar on the left edge
    # (x 6-10 sits in the unscaled left border, y 16-48 in the stretched middle band of border=16)
    sel = rounded(64, 64, 16)
    sel.putalpha(sel.getchannel("A").point(lambda a: round(a * 0x1F / 255)))
    ImageDraw.Draw(sel).rectangle((6, 16, 9, 47), fill=token("accent") + (255,))
    files[OUT / "category_selected.png"] = sel
    files[OUT / "pill.png"] = rounded(112, 56, 28)
    files[OUT / "circle.png"] = rounded(128, 128, 64)
    files[OUT / "wordmark.png"], files[OUT / "wordmark_dot.png"] = wordmark()
    files[ROOT / "resources" / "icon.png"] = addon_icon()
    # keyboard/numeric keys: Estuary's roundbutton-fo geometry (80 px circle centred in 120), so the
    # focus circle of a key in a tight grid (negative itemgap) does not overlap its neighbours
    inset = Image.new("RGBA", (120, 120), (255, 255, 255, 0))
    inset.paste(rounded(80, 80, 40), (20, 20))
    files[OUT / "circle_inset.png"] = inset
    files[OUT / "toggle_track.png"] = rounded(TRACK_W, TRACK_H, TRACK_H / 2)
    files[OUT / "toggle_on.png"] = toggle(True)
    files[OUT / "toggle_off.png"] = toggle(False)
    # slider bar: a thin rounded track centred in a KNOB-high canvas. Kodi draws a slider's nib
    # knob_height x control_height / bar_height tall from the bar's top edge, so a bar exactly as high
    # as slider_knob makes the nib as tall as the control and centred on the track. Use border="20,0,20,0".
    slider = Image.new("RGBA", (2 * KNOB, KNOB), (255, 255, 255, 0))
    slider.paste(rounded(2 * KNOB, SLIDER_TRACK, SLIDER_TRACK / 2), (0, (KNOB - SLIDER_TRACK) // 2))
    files[OUT / "slider_track.png"] = slider
    files[OUT / "slider_knob.png"] = slider_knob()
    files[OUT / "clear.png"] = Image.new("RGBA", (128, 128), (0, 0, 0, 0))  # invisible slider bar: same height as circle.png, so a slider sizes its circle nib to the control height
    files[OUT / "bar.png"] = rounded(12, 5, 2.5)  # progress bar, 5px high: use border="2"
    files[OUT / "mask_tile24.png"] = rounded(208, 312, 24)  # poster tile
    files[OUT / "mask_tile24_wide.png"] = rounded(448, 252, 24)  # landscape tile
    files[OUT / "mask_tile24_banner.png"] = rounded(860, 159, 24)  # banner tile (library view 55)
    # Media info 3 banner rows (mi2_list_w x mi3_banner_h, radius 16). Kodi crops `scale` art by drawing it
    # oversized and clipping, which also stretches a diffuse mask, so the corners are an overlay instead:
    # page-coloured outside the radius (tint surface_base).
    files[OUT / "banner_corners.png"] = inverse(rounded(600, 111, 16))
    # focus glow round a focused tile (tint accent): 9-slice for the radius-24 tiles (border 40) and the
    # radius-16 Media info 3 banners (border 32), whole for the round cast portraits (poster_w)
    files[OUT / "focus_glow24.png"] = focus_glow(52, 52, 24)
    files[OUT / "focus_glow16.png"] = focus_glow(36, 36, 16)
    files[OUT / "focus_glow_circle.png"] = focus_glow(208, 208, 104)
    # 256 across the ramp, not 8: Kodi filters the stretched texture against its transparent edge, so
    # half a texel at each end fades out (8 px wide -> the last 120 px of a 1920 scrim showed through)
    files[OUT / "gradient_bottom.png"] = ramp(256, 512, vertical=True)
    files[OUT / "gradient_left.png"] = ramp(512, 256, vertical=False)
    files[OUT / "text_fade.png"] = text_fade()
    for name in ICONS:
        files[OUT / "icons" / f"{name}.png"] = icon(name)
    # partly watched: Lucide's contrast glyph (a circle and a half disc) with the half disc filled, a pie
    contrast = (LUCIDE / "contrast.svg").read_text()
    files[OUT / "icons" / "partial.png"] = icon("contrast", svg=contrast.replace('<path d=', '<path fill="currentColor" d=', 1))
    for name, glyph in SETTINGS_ICONS.items():
        # Lucide fills its box more than Estuary's glyphs did: 128 px centred reads at the same weight
        tile = Image.new("RGBA", (256, 256), (255, 255, 255, 0))
        tile.alpha_composite(icon(glyph, 128), (64, 64))
        files[ROOT / "media" / "icons" / "settings" / f"{name}.png"] = tile
    # shown 30 px high on the info page (IMDb, tomato, splat), TMDB's bare wordmark 20; IMDb 20 in list rows
    files[OUT / "ratings" / "imdb.png"] = sheet_mark("imdb", 60)
    files[OUT / "ratings" / "imdb_row.png"] = sheet_mark("imdb", 40)
    files[OUT / "ratings" / "tmdb.png"] = sheet_mark("tmdb", 40)
    files[OUT / "ratings" / "rt_fresh.png"] = sheet_mark("tomato", 60)
    files[OUT / "ratings" / "rt_rotten.png"] = rotten_splat(60)
    for name in DEFAULTS:
        files[ROOT / "media" / f"Default{name}.png"] = default_icon(name)
    for code, name in WEATHER.items():
        files[OUT / "weather" / f"{code}.png"] = icon(name, 128)
    return {p: png(im) for p, im in files.items()}


def main() -> int:
    built = build()
    if "--check" in sys.argv:
        stale = [p.relative_to(ROOT) for p, b in built.items() if not p.exists() or p.read_bytes() != b]
        for p in stale:
            print(f"out of date: {p}")
        return 1 if stale else 0
    for p, b in built.items():
        p.parent.mkdir(parents=True, exist_ok=True)
        if not p.exists() or p.read_bytes() != b:
            p.write_bytes(b)
    return 0


if __name__ == "__main__":
    sys.exit(main())
