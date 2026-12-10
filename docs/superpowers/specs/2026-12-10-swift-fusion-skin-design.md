# Swift Fusion — Kodi Omega skin, design

Date: 2026-12-10
Addon id: `skin.swift.fusion` (working name; display name "Swift Fusion")

## Intent

A Kodi 21 (Omega) skin that carries the look of Swiftly Player (`~/git_repo/Personal/swiftly-player`) over to Kodi, so the owner can install it on their own Kodi box. The owner loves Swiftly's clean aesthetic: calm near-black neutral surfaces, Inter type, one teal accent, generous margins, rows of tiles, a hero-image detail page with a white primary button.

Kodi is used **primarily for movies and TV series**. Those screens must look and feel like Swiftly. Every other screen (settings, add-ons, music, PVR, system dialogs) must still work and look coherent, but need not be bespoke.

## Goals

1. Installable zip for Kodi 21.x (tested on Kodi 21.3, `xbmc.gui` 5.17.0), 1920×1080 base resolution.
2. Bespoke Swiftly-style screens for the movie/series path:
   - Home
   - Video library: movies, TV shows, seasons, episodes (list/grid views)
   - Info dialog (DialogVideoInfo) for movie, show, season, episode
   - Video OSD + seek bar (VideoOSD, DialogSeekBar), pause/info overlay
   - Search (video)
   - Context menu, select dialog, yes/no dialog, busy/notification
3. Every remaining window still functions and inherits the Swiftly look through shared styles (colors, fonts, focus textures, buttons, lists, dialog frames).
4. One source of truth for design values: colors in one color file, fonts in one font file, sizes/textures via shared includes/constants. No hex values or font sizes typed inline in window XML.

## Non-goals

- Music, PVR/Live TV, games and pictures get no bespoke screens (inherited Estuary layouts, restyled).
- No multiple color themes/looks in v1 (Swiftly has "Looks"; teal only for now).
- No support for resolutions other than the 16:9 1920×1080 folder in v1 (Kodi scales it).
- Not publishing to the official Kodi repo.

## Anti-goals (would be failure even if it "works")

- Looks like Estuary with new colors on the screens the owner actually uses.
- Any reachable window renders blank, unreadable (e.g. light text on white focus), or unfocusable.
- Using Swiftly's name, wordmark or icon in the skin UI. Swiftly is a third-party project; we borrow its design language (token values, layout proportions), not its branding.
- Hard-coded design values scattered across windows.

## Constraints

- **Base:** Estuary 4.0.0 as shipped with Kodi 21.3. License GPL-2.0 (code) + CC BY-SA 4.0 (media) → this skin is GPL-2.0 / CC BY-SA 4.0 too; keep `LICENSE.txt` and credit Estuary in `addon.xml`.
- **Estuary media is packed** in `Textures.xbt` in the installed app. Source PNGs/XML must come from the `xbmc/xbmc` repo at tag `21.3-Omega`, path `addons/skin.estuary/`.
- **Font:** Inter (OFL 1.1), bundled as static TTFs (Regular 400, Medium 500, SemiBold 600, Bold 700). Kodi doesn't do variable-font weights reliably, hence static files. Include the OFL licence.
- **Kodi rendering limits:** no live blur; rounded corners and shadows are done with 9-slice textures (`border=`) and `diffuse` masks on images; animations are Kodi `<animation>` (zoom/fade/slide) only.
- **Target device (owner):** NVIDIA Shield with the Shield remote. Mid-range GPU: backdrops and zoom animations are fine, but keep textures sized for 1080p and avoid stacking many full-screen fanart layers. The remote has no dedicated context-menu button, so bespoke screens provide on-screen "more" (⋯) buttons wherever the context menu would otherwise be the only way to reach an action.
- **Data source (owner):** the local Kodi video library, movies and TV shows, on the Shield. Home rows use the library (`videodb://`, smart playlists, helper add-on), never Jellyfin/Plex plugins.
- **Helper add-ons are allowed (owner).** The skin may declare dependencies in `addon.xml` that Kodi auto-installs from the official repo. Primary: `script.embuary.helper` for the mixed "Continue watching" rail and "Next up". Add other helpers if a goal needs them (each must be in the official Omega repo). Verify Omega availability of each before relying on it; if one is missing, fall back to a small Python service bundled in the skin.
- **Local test target:** `/Applications/Kodi.app` (21.3) on macOS; skin installed by symlinking into `~/Library/Application Support/Kodi/addons/skin.swift.fusion`. The Mac library now has real data: 377 movies, 55 TV shows, 1227 episodes. Nothing is watched or in progress yet, so to test Continue watching / Next up the builder marks a few items watched and sets resume points through Kodi itself (play and stop, or the JSON-RPC `VideoLibrary.Set*Details` calls), never by writing to the database directly. The owner syncs watched status with Trakt on the Shield; the Mac has no Trakt add-on, so test marks stay local — never install Trakt on the test Mac. Final check on the Shield by installing the zip.

## Approaches considered

- **A. Recolor Estuary** — swap colors/fonts/textures only. Fast, full coverage, but the layouts stay Estuary, so it doesn't deliver the Swiftly look on the main screens. Rejected.
- **B. From scratch** — cleanest, but 100+ windows to write; months of finding broken dialogs. Rejected.
- **C. Hybrid (chosen by owner)** — fork Estuary for coverage; replace its shared building blocks with Swiftly-styled ones so every dialog inherits the look; rewrite the movie/series screens from scratch to Swiftly's TV layout. Leftover Estuary windows can be rebuilt later, one at a time.

## Design source of truth (from swiftly-player)

All values come from `crates/swiftly-design/src/tokens_generated.rs` (palette) and `Werkzeuge/tv-spec.json` + `Sources/tvOS/Style.swift` (TV measures). Apple TV points map 1:1 to Kodi's 1920×1080 coordinates.

### Colors → `colors/defaults.xml` (Kodi color names, `AARRGGBB`)

| Kodi name | Token | Value |
|---|---|---|
| `surface_base` | surface.base | FF0A0A0B |
| `surface_group` | surface.group | FF131314 |
| `surface_control` | surface.control | FF1A1A1C |
| `surface_raised` | surface.raised | FF232326 |
| `surface_pressed` | surface.pressed | FF2C2C30 |
| `surface_focus` | surface.focus | 1FFFFFFF |
| `surface_overlay` | surface.overlay | 80000000 |
| `text_primary` | text.primary | FFF5F5F7 |
| `text_secondary` | text.secondary | FFB4B4B9 |
| `text_tertiary` | text.tertiary | FF9A9A9C |
| `text_on_accent` | text.on-accent | FF061212 |
| `text_on_focus` | (focus fill is white) | FF0A0A0B |
| `accent` | accent.selection | FF50D5DA |
| `accent_light` | accent.selection-light | FF7AE6EA |
| `accent_quiet` | accent.selection-quiet | FF113435 |
| `border_hairline` | border.hairline | 1AFFFFFF |
| `state_warning` / `state_error` | state.* | FFE8833A / FFEF6567 |
| `ring_track` | ring.track | 4DFFFFFF |
| `badge_resolution` / `badge_video` / `badge_audio` / `badge_range` | badge.* | FF7E3BB7 / FF3F4C9D / FF3B3B40 / FF784C28 |

Estuary's own color names (e.g. `button_focus`, `dialog_tint`) are remapped to these so inherited windows pick them up.

### Type → `fonts/Font.xml`

Inter throughout. Font set names describe role, not size: `title_large` 48/Bold, `section` 44/Bold (rail headers), `list_title` 30/SemiBold, `body` 28/Regular, `caption` 24/Medium, `small` 22/Regular, plus OSD clock/time. Estuary's font names (`font10`…`font45`, `font_flag` etc.) are aliased to the nearest role so inherited windows render in Inter.

### Measures (shared `<constant>`s in `xml/Constants.xml`, or `<variable>`/include params)

- Page edges: 80 left/right, 60 top.
- Poster tile 208×312; landscape tile 448×252; tile spacing 40; rail header→tiles 24; between rails 72.
- Corners: control 16, tile 24, small 14, area 26.
- Hero (detail page) height 510; detail text width 1040; primary button height 76; chip height 56.
- Focus: tiles zoom 1.06 (posters 1.1 small, wide 1.03), 140 ms ease-out; focused control = white fill with dark text (`text_on_focus`); unfocused control = `surface_control`.
- Progress bars: 5 px high, rounded, `accent` on `ring_track`.

## Screen designs (bespoke)

**Navigation model (Claude's call, Swiftly-style):** selecting a movie, show or episode tile anywhere (Home, Library, Search) opens the Info dialog first; playback starts from its primary button. Selecting a season inside a show's Info opens that season's episode list (library MyVideoNav at the season path, in the bespoke episode-list view). Long-press / context menu still works as in Kodi.

**Home** — no left side menu. Top bar at y=60: skin wordmark text "Fusion" (not Swiftly's logo) left, then a horizontal tab row (Home, Movies, TV Shows, Search, More, Settings) — focused tab white pill, selected-unfocused tab `surface_focus` pill. Clock and a power icon (Estuary's shutdown menu) right. **More** (Claude's call) is a simple grid page reaching Music, Add-ons, Pictures, Live TV, Favourites, Weather, Videos → Files, so every Estuary window stays reachable. Below: vertical stack of rails, each with a 44 Bold header:
1. Continue watching (in-progress movies + episodes) — landscape tiles with accent progress bar and title below.
2. Next up (next unwatched episode of in-progress shows) — landscape tiles, "S1 · E3" caption.
3. Recently added movies — posters.
4. Recently added episodes — landscape.
5. Unwatched movies (random) — posters.
Background `surface_base`; focused item's fanart faintly behind the top of the page (low opacity, gradient to base) — optional, behind a skin setting.

**Library (MyVideoNav)** — top bar same as Home; title + item count; views: Poster grid (7 columns, matching Swiftly's `gridColumns = 7`), Landscape grid, List (rows with thumb, title, year · runtime, watched check). View switching via Kodi's standard view IDs so Kodi remembers per-content views.

**Info dialog** — full-screen, Swiftly detail page: fanart hero at top (510 high, fading into `surface_base`), title 48 Bold, meta line "2012 · 12 min · Science Fiction" in `text_secondary`; chips row (resolution/HDR/audio badges using `badge_*`, rating ★); white primary button "Play" / "Resume at 6 min" with progress bar under it; row of square icon buttons (watchlist/favourite, trailer, mark watched, more) on `surface_control`; plot (3 lines, expandable), director; Cast rail (circle portraits); for shows: Seasons rail; for seasons: Episodes list.

**Seasons / Episodes** — episode list rows: landscape still 448×252 left, "1. Title", runtime, plot two lines, watched state.

**OSD** — bottom gradient scrim; title + subtitle line; thin accent progress bar with times; row of round icon buttons (play/pause, skip, subtitles, audio, chapters, settings) — focused = white fill. Pause shows the same. Seek bar dialog uses the same bar.

**Search** (Claude's call: custom window, not Kodi's native search) — on-screen keyboard/edit control left or top; results rails (Movies, TV shows, Episodes) in the same tile styles, fed by library containers filtered on the typed text (via the helper add-on or xsp filters). Results refresh after typing pauses.

**Common dialogs** — context menu, select, yes/no, OK, progress, notification: `surface_group` panel, corner 26, list rows height 84 with white-fill focus.

## Inherited windows (restyled through shared pieces)

Everything else from Estuary (settings windows, add-on browser, file manager, music, PVR, system info, keyboard, sliders, etc.) keeps its layout but uses the remapped colors, Inter fonts, Swiftly focus textures and dialog frames. Textures to replace: button focus/nofocus, list focus, dialog background, radio/toggle (84×50 track, 40 knob, accent when on), slider, scrollbar, spinner, OSD icons where the set clashes.

## Packaging

- `addon.xml` (id, version 0.1.0, provider, `xbmc.gui` 5.17.0, Estuary credit), `icon.png`, `fanart.jpg`, `LICENSE.txt`, `fonts/OFL.txt`.
- `media/` as loose PNGs during development; a build script packs with `TexturePacker` into `Textures.xbt` for the release zip if available, otherwise ships loose PNGs (Kodi accepts both).
- `build.sh` → `dist/skin.swift.fusion-<version>.zip`, installable via "Install from zip file".

## Left to the builder

- Exact Kodi window/control IDs and include structure (follow Estuary's conventions where kept).
- Which icon set for OSD/buttons (Lucide is what Swiftly uses — ISC licence, fine to bundle as PNGs).
- Texture production method (SVG → PNG script is fine).
- Exact helper add-on calls for Continue watching / Next up / Search, as long as they give a mixed movie+episode rail and the next unwatched episode per in-progress show.
- Order of work; suggested: scaffold fork + tokens/fonts/focus → common dialogs → Home → Library → Info → OSD → Search → sweep of inherited windows.

---

## Addendum 1 — Polish round (owner feedback, 2026-12-10)

Owner reviewed v0.1 live on the Mac. Reference for look and feel (inspiration only, nothing copied): Arctic Fuse screenshots in `~/git_repo/kodi-arctic-fuse/` — keep Swiftly's minimal, smooth style.

1. **Detail page backdrop** — anchor the fanart top-right, about 2/3 of the screen wide and reaching roughly halfway down, fading out to the left and bottom into `surface_base`, so most of the image is visible behind the text (Swiftly TV / Arctic Fuse style). Text column stays left.
2. **Add-on settings dialogs** (seen with Gismeteo) — the right-hand OK / Cancel / Defaults buttons are oversized blocks, and the selected category is a light-grey fill. Restyle DialogAddonSettings (and DialogSettings, same structure) to compact Swiftly buttons and the standard category focus/selected states.
3. **Weather in the top bar** — when a weather add-on provides current conditions, show today's icon + temperature next to the clock (hidden otherwise).
4. **More library views** — add the four Embuary-style views, re-implemented in this skin's style (Embuary's layouts as reference only, no code copied): Poster list (list left, big poster + plot right), Big poster wall (5 per row), Info wall (poster wall with backdrop + details of the focused item above), Banner list (TV shows). Each shows the extra movie/show info it needs.
5. **Search field** — centred under the top bar.
6. **Landscape grid** — 4 per row with slightly smaller tiles, filling the width.
7. **Detail page ⋯ menu** — appears top-left; centre it like the other dialogs.
8. **Episode list back item** — the ".." back button at the very top looks out of place; integrate it (e.g. inline with the header) or drop it in favour of Back. **Update (owner):** keep Kodi's ".." items everywhere, as other skins do; the first-launch prompt no longer turns off `filelists.showparentdiritems`, so the views must render ".." well.
9. **Weather window** — the focused summary card is solid white, making its white text invisible; use the inherited translucent focus or dark text.
10. **Finish Task 11** — review and complete the partial inherited-window sweep (committed as 9f6ca9e, unreviewed), including the two flaky tests.
11. **Logo / wordmark** for "Fusion" — at the very end, separate step.

Owner notes: leftover test watch-state stays (useful for viewing). Repo remote: github.com/code-by-gunnar/skin.swift.fusion (private).
