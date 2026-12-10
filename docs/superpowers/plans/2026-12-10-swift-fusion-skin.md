# Swift Fusion Kodi Skin Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** An installable Kodi 21 (Omega) skin, `skin.swift.fusion`, that forks Estuary for coverage and rebuilds the movie/series screens in Swiftly Player's TV design.

**Architecture:** Estuary 21.3-Omega source is copied into the repo and renamed. All design values live in three files (`colors/defaults.xml`, `xml/Font.xml`, `xml/Constants.xml`) plus generated textures. The movie/series windows are rewritten; every other window inherits the look through Estuary's shared includes, which are restyled. Behavior is tested against the running Kodi on this Mac via JSON-RPC (TCP 9090, already enabled, no auth); structure is tested by a lint script; looks are checked by screenshots against Swiftly reference images.

**Tech Stack:** Kodi skin XML (`xbmc.gui` 5.17.0), Python 3 + pytest (lint, JSON-RPC harness, texture generation with Pillow + resvg-py in `.venv`), `script.embuary.helper` 2.0.8 (Omega repo), Inter (OFL), Lucide icons (ISC).

**Spec:** `docs/superpowers/specs/2026-12-10-swift-fusion-skin-design.md`

## Global Constraints

- Kodi 21.x, `xbmc.gui` 5.17.0; base resolution folder `xml`, 1920×1080 16:9 only.
- Addon id `skin.swift.fusion`, display name "Swift Fusion", version 0.1.0; credit Estuary (phil65, Ichabod Fletchman); license "CC BY-SA 4.0, GNU GENERAL PUBLIC LICENSE Version 2.0"; keep `LICENSE.txt`; ship `fonts/OFL.txt` and Lucide's ISC licence.
- No Swiftly name, wordmark or icon anywhere in the skin. Wordmark text is "Fusion".
- Design values come only from the spec's tables (colors, type roles, measures). No `AARRGGBB` literal or raw font size in any window XML; bespoke windows reference color names, font role names and `$NUMBER`/constants only.
- Never write to Kodi's databases directly; change watched/resume state only through JSON-RPC (`VideoLibrary.SetMovieDetails` / `SetEpisodeDetails` with `playcount` / `resume`). Never install Trakt on this Mac.
- Rails/views read the local video library only (`videodb://`, smart playlists, `plugin://script.embuary.helper/...`).
- Every bespoke screen offers an on-screen ⋯ button wherever the context menu would be the only path to an action (Shield remote).
- Fixed IDs (later tasks and tests depend on these):
  - Windows: Home 10000, MyVideoNav 10025, DialogVideoInfo 12003, VideoOSD 12901, DialogSeekBar 10115, `Custom_1100_More.xml` (1100), `Custom_1101_Search.xml` (1101).
  - Top bar tab grouplist id 9000 in every window that shows the top bar (include `TopBar`).
  - Home rail containers: 5100 Continue watching, 5200 Next up, 5300 Recently added movies, 5400 Recently added episodes, 5500 Unwatched movies.
  - Library view ids: 50 List, 51 Poster grid, 52 Landscape grid, 53 Episode list.
  - Search: edit control 9100, result containers 9110 movies, 9120 shows, 9130 episodes.
  - DialogVideoInfo: keep Kodi's hard-coded button ids exactly as Estuary's `DialogVideoInfo.xml` uses them (play, resume, trailer, etc.); cast list 50; seasons/episodes rail 5000.

## Review Focus

1. Remote-only navigation dead ends: every bespoke screen must be fully navigable with up/down/left/right/select/back, focus never lands on an invisible or disabled control, and Back from any bespoke screen returns where you came from. Test: `test_focus_walk` (Task 11) walks each bespoke window with arrow keys and asserts `currentcontrol` changes are always to a visible control and Back closes/returns.
2. Empty states: a rail with zero items (nothing in progress, no Next up) must hide entirely, not leave a header over blank space; an empty library view shows a message. Test: `test_empty_rails_hidden` (Task 6).
3. Missing artwork: items with no fanart, no poster or no landscape thumb must render a neutral `surface_control` tile with the title, never a transparent hole. Test: `test_missing_art_fallback` (Task 7) uses an item whose art is cleared via `VideoLibrary.SetMovieDetails {"art": {"poster": ""}}` and screenshots the tile.
4. Long text: very long titles, long plots and many genres must truncate with ellipsis inside their slot, never overlap neighbors. Test: `test_long_title_truncates` (Task 8) checks a title over 60 characters on the Info dialog by screenshot.
5. Specials and odd episodes: season 0 (Specials), multi-episode files and shows with one season must open correctly from the show Info page. Test: `test_specials_season_opens` (Task 8).

---

## File Structure

```
skin.swift.fusion/
  addon.xml                     # id, deps (embuary helper), res folder
  LICENSE.txt  icon.png  fanart.jpg
  colors/defaults.xml           # ONLY place for color values (spec table + Estuary name remaps)
  fonts/Inter-*.ttf  fonts/OFL.txt
  language/resource.language.en_gb/strings.po
  media/                        # loose PNGs (generated ones under media/fusion/)
  xml/
    Font.xml                    # ONLY place for font sizes (roles + Estuary aliases)
    Constants.xml               # measures from the spec as <constant>s
    Includes_Fusion.xml         # TopBar, Rail, PosterTile, LandscapeTile, PrimaryButton, IconButton, Chip, ProgressBar
    Home.xml  MyVideoNav.xml  View_5x_*.xml  DialogVideoInfo.xml
    VideoOSD.xml  DialogSeekBar.xml  Custom_1100_More.xml  Custom_1101_Search.xml
    DialogContextMenu.xml DialogSelect.xml DialogConfirm.xml DialogProgress.xml DialogNotification.xml DialogBusy.xml
    (all other Estuary windows, inherited)
  tools/
    lint.py                     # structural checks
    kodi.py                     # JSON-RPC harness over TCP 9090
    make_textures.py            # generates rounded 9-slice/mask/icon PNGs from the spec
    bespoke.txt                 # list of rebuilt window files the strict lint applies to
    build.sh                    # -> dist/skin.swift.fusion-<version>.zip
  tests/
    test_lint.py  test_skin_loads.py  test_home.py  test_library.py
    test_info.py  test_osd.py  test_search.py  test_dialogs.py  test_inherited.py
  screenshots/  dist/  .venv/   # gitignored
```

Install for testing: `ln -s "$PWD" ~/Library/Application\ Support/Kodi/addons/skin.swift.fusion`. Kodi log: `~/Library/Logs/kodi.log`.

---

### Task 1: Repo, Estuary fork and lint

**Files:**
- Create: `.gitignore`, `tools/lint.py`, `tools/bespoke.txt` (empty), `tests/test_lint.py`, `tests/fixtures/lint/*`
- Create (copied): everything from `xbmc/xbmc` tag `21.3-Omega`, path `addons/skin.estuary/` (sparse checkout into the scratchpad, copy in), except `media/*.xbt` (source PNGs are in the repo's `media/`)
- Modify: `addon.xml` (id, name, version 0.1.0, provider "Gunnar", Estuary credit in description, add `<import addon="script.embuary.helper" version="2.0.8"/>`)

**Interfaces:**
- Produces: `python3 tools/lint.py [--strict-only]` exit 0 when clean; prints `file:line: rule: message`. Rules:
  - `xml-wellformed` — every `xml/*.xml`, `colors/*.xml`, `addon.xml` parses.
  - `include-defined` — every `<include>Name</include>` / `<include content="Name">` resolves to an `<include name="Name">` (or a `<variable>`/`<constant>` where applicable).
  - `texture-exists` — every literal texture path in `<texture>`, `<texturefocus>`, etc. (skip values containing `$`) exists under `media/`.
  - `string-defined` — every `$LOCALIZE[31xxx–33xxx]` id exists in `strings.po`.
  - `no-color-literal` (strict, files in `bespoke.txt` + `Includes_Fusion.xml`) — no `[0-9A-Fa-f]{8}` color value.
  - `no-raw-font` (strict) — `<font>` values must be role names defined in `Font.xml` (not `font10`…).

- [ ] **Step 1:** `git init`; `.gitignore` with `screenshots/ dist/ .venv/ __pycache__/`; `python3 -m venv .venv && .venv/bin/pip install pytest pillow resvg-py`.
- [ ] **Step 2: Write failing tests** `tests/test_lint.py`: one fixture skin per rule under `tests/fixtures/lint/` that violates exactly that rule; assert `lint.run(fixture_dir)` returns exactly one finding with that rule name; plus a clean fixture returns `[]`.
- [ ] **Step 3:** Run `.venv/bin/pytest tests/test_lint.py -v` → FAIL (no module).
- [ ] **Step 4:** Implement `run(skin_dir: Path, strict_files: set[str]) -> list[Finding]` (`Finding = (file, line, rule, message)`) in `tools/lint.py` with stdlib `xml.etree`.
- [ ] **Step 5:** Tests pass.
- [ ] **Step 6:** Fetch Estuary source, copy in, rename id/name in `addon.xml`. Run `python3 tools/lint.py` on the fork → expected 0 findings (Estuary is clean); any finding is a lint bug to fix, not a skin edit.
- [ ] **Step 7:** Commit "chore: fork Estuary 21.3-Omega as skin.swift.fusion, add lint".

### Task 2: Kodi harness and skin-loads test

**Files:**
- Create: `tools/kodi.py`, `tests/conftest.py`, `tests/test_skin_loads.py`, `tests/testhelper/script.fusion.testhelper/{addon.xml,default.py}`

**Interfaces:**
- Produces (`tools/kodi.py`):
  - `rpc(method: str, params: dict | None = None) -> dict` — newline-free JSON over TCP `localhost:9090`, returns `result`, raises on `error`.
  - `info(*labels: str) -> dict[str, str]` — `XBMC.GetInfoLabels`.
  - `cond(expr: str) -> bool` — `XBMC.GetInfoBooleans`.
  - `builtin(cmd: str)` — JSON-RPC has no builtin call, so this runs `Addons.ExecuteAddon {"addonid": "script.fusion.testhelper", "params": {"builtin": cmd}}`. The test helper is a 10-line script add-on in `tests/testhelper/script.fusion.testhelper/` (symlinked into Kodi's addons on the dev Mac only, never packaged) that calls `xbmc.executebuiltin(cmd)`; with `params {"dialog": "yesno"|"ok"|"progress"}` it opens that `xbmcgui` dialog (used by Task 5).
  - `action(name: str)` — `Input.ExecuteAction` (preferred over `builtin` for actions).
  - `window() -> int` — current window id (`GUI.GetProperties currentwindow`).
  - `focused() -> tuple[int, str]` — `(control id, label)` from `GUI.GetProperties currentcontrol` + `System.CurrentControlId`.
  - `press(*keys: str, wait: float = 0.4)` — `Input.Up/Down/Left/Right/Select/Back/ContextMenu/Info`.
  - `screenshot(name: str) -> Path` — sets `debug.screenshotpath` to `screenshots/` once, `Input.ExecuteAction screenshot`, renames the newest file to `screenshots/<name>.png`.
  - `wait_for(expr: str, timeout: float = 5) -> bool` — polls `cond`.
  - `log_mark() -> int` / `log_errors_since(mark: int) -> list[str]` — byte offset into `~/Library/Logs/kodi.log`; returns lines containing `ERROR` that mention skin/XML/include/texture/control.
  - `use_skin(addon_id: str)` — `Settings.SetSettingValue lookandfeel.skin`, then confirm the "keep skin?" dialog (`press("Select")` when `Window.IsActive(yesnodialog)`), then `wait_for("Skin.CurrentTheme | true")` and `System.AddonIsEnabled`.
- `tests/conftest.py`: session fixture `kodi` that calls `use_skin("skin.swift.fusion")`, yields the module, and restores `skin.estuary` at the end only if env `FUSION_RESTORE=1`.

- [ ] **Step 1:** Prereq: symlink the repo into Kodi's addons folder; in Kodi, enable the add-on (`Addons.SetAddonEnabled`); `script.embuary.helper` gets installed from the repo when the skin is enabled — if it does not, install via `Addons.ExecuteAddon`/`InstallAddon(script.embuary.helper)` builtin and record that in this task's notes.
- [ ] **Step 2: Failing test** `test_skin_loads`: `use_skin`; assert `rpc("Settings.GetSettingValue", {"setting":"lookandfeel.skin"})["value"] == "skin.swift.fusion"`; `builtin("ReloadSkin()")`; assert `log_errors_since(mark) == []`; assert `window() == 10000`.
- [ ] **Step 3:** Run → FAIL (no harness).
- [ ] **Step 4:** Implement `tools/kodi.py`.
- [ ] **Step 5:** `.venv/bin/pytest tests/test_skin_loads.py -v` → PASS; `screenshot("00-estuary-fork-home")` shows Estuary as expected.
- [ ] **Step 6:** Commit "test: JSON-RPC harness; fork loads cleanly".

### Task 3: Design tokens — colors, fonts, constants

**Files:**
- Modify: `colors/defaults.xml` — replace with the spec's color table (exact names/values) and remap every Estuary color name to one of those (e.g. `button_focus` → white focus fill, `dialog_tint` → `surface_group`, `text_label`/`white` → `text_primary`, `grey` → `text_tertiary`, `primary_background` → `surface_base`); remove `colors/` theme variants and `themes/` that would reintroduce Estuary colors (keep folder only if Estuary includes reference it).
- Create: `fonts/Inter-Regular.ttf`, `Inter-Medium.ttf`, `Inter-SemiBold.ttf`, `Inter-Bold.ttf`, `fonts/OFL.txt` (from rsms/inter release 4.x, static TTF).
- Modify: `xml/Font.xml` — fontset `Default` (id "Default", unicode true) with roles `title_large` 48 Bold, `section` 44 Bold, `list_title` 30 SemiBold, `body` 28 Regular, `caption` 24 Medium, `small` 22 Regular, `osd_time` 30 Medium, `clock` 30 SemiBold; and every Estuary font name aliased to the nearest role size in Inter. Drop Estuary's other fontsets except "Arial"-based fallback for CJK if present.
- Create: `xml/Constants.xml` (and add to `xml/Includes.xml`'s `<include file=...>`): `edge_page 80`, `edge_top 60`, `poster_w 208`, `poster_h 312`, `landscape_w 448`, `landscape_h 252`, `tile_gap 40`, `rail_header_gap 24`, `rail_gap 72`, `hero_h 510`, `detail_w 1040`, `button_h 76`, `chip_h 56`, `row_h 84`, `bar_h 5`, `topbar_h 68`, `grid_columns 7`.
- Test: `tests/test_tokens.py`

- [ ] **Step 1: Failing test** `test_tokens.py`: parse `colors/defaults.xml`, assert each spec name→value pair (e.g. `accent == "FF50D5DA"`, `surface_base == "FF0A0A0B"`, `text_primary == "FFF5F5F7"`) and that every color name used anywhere in `xml/` is defined; parse `Font.xml`, assert role sizes (48/44/30/28/24/22) and filenames `Inter-*.ttf` exist; assert every `font` referenced in `xml/` is defined in fontset `Default`.
- [ ] **Step 2:** Run → FAIL.
- [ ] **Step 3:** Implement the three files and add fonts.
- [ ] **Step 4:** Tests pass; `test_skin_loads` still passes (no log errors); lint clean.
- [ ] **Step 5:** Screenshots of Home, Settings → Interface, a select dialog: everything in Inter, near-black neutral surfaces, teal only as accent. Review against `swiftly-player/.github/images/screens-*.webp`.
- [ ] **Step 6:** Commit "feat: Swiftly design tokens (colors, Inter, constants)".

### Task 4: Shared textures and focus style

**Files:**
- Create: `tools/make_textures.py`, `media/fusion/*.png`, `media/fusion/icons/*.png`, `tests/test_textures.py`
- Modify: Estuary's shared includes/textures so inherited windows use them: button focus/nofocus, list item focus, dialog panel, radio button on/off (toggle), slider bar/nib, scrollbar, spinner, edit field, progress bar.

**Interfaces:**
- Produces textures (white or alpha masks, tinted with `colordiffuse` from color names — never baked colors except icons on white):
  - `fusion/rr16.png`, `rr24.png`, `rr26.png`, `rr14.png` — 9-slice rounded rect, white, use `border="r"` with r = radius.
  - `fusion/mask_tile24.png` — diffuse mask for rounded poster/landscape images.
  - `fusion/circle.png` — cast portraits / icon buttons.
  - `fusion/pill.png` — fully rounded (tabs, chips, progress bar), border 28.
  - `fusion/toggle_track.png` 84×50, `toggle_knob.png` 40×40.
  - `fusion/gradient_bottom.png`, `gradient_left.png` — hero and OSD scrims (black → transparent).
  - `fusion/icons/<lucide-name>.png` 64×64 white: play, pause, rotate-ccw, rotate-cw, skip-forward, skip-back, subtitles, audio-lines, list (chapters), settings, bookmark, film (trailer), circle-check, ellipsis, search, power, star, chevron-down.
- `make_textures.py` is deterministic and idempotent; `--check` exits 1 if regenerating would change a file.

- [ ] **Step 1: Failing test** `test_textures.py`: run `make_textures.py --check` → exit 0; assert sizes (`rr16.png` corners: pixel (0,0) alpha 0, center alpha 255; `toggle_track.png` is 84×50); every icon listed exists and is 64×64.
- [ ] **Step 2:** Run → FAIL.
- [ ] **Step 3:** Implement generator (Pillow, 4× supersampled then downscaled for antialiasing; icons via resvg-py from Lucide SVGs fetched into `tools/lucide/` with its LICENSE).
- [ ] **Step 4:** Point Estuary's shared button/list/dialog/toggle/slider includes at the new textures with color names: unfocused control `surface_control`, focused control white with `text_on_focus` label, selected-unfocused `surface_focus`, dialog panel `surface_group` with `rr26`, toggle on = `accent` track.
- [ ] **Step 5:** Tests + lint + `test_skin_loads` pass. Screenshots: Settings → Player (toggles, sliders, spinners), keyboard dialog, add-on browser. Check: no light-on-white text on focus anywhere in those three.
- [ ] **Step 6:** Commit "feat: Swiftly focus style and shared textures".

### Task 5: Common dialogs

**Files:**
- Modify (rewrite): `xml/DialogContextMenu.xml`, `DialogSelect.xml`, `DialogConfirm.xml`, `DialogProgress.xml`, `DialogNotification.xml`, `DialogBusy.xml`; add each to `tools/bespoke.txt`
- Create: `xml/Includes_Fusion.xml` (start it here: `DialogPanel`, `DialogRow`, `PrimaryButton`, `SecondaryButton`)
- Test: `tests/test_dialogs.py`

**Interfaces:**
- Produces includes (params via `$PARAM`): `DialogPanel(width, height)`, `DialogRow` (itemlayout/focusedlayout for row_h 84, white-fill focus), `PrimaryButton(id, label)` (white fill, dark label, `button_h`), `SecondaryButton(id, label)` (`surface_control`, focused white).

- [ ] **Step 1: Failing tests:** open each dialog through builtins — `Notification(Test,Body,3000)`; context menu via `press("ContextMenu")` on a library item; select via `Settings` spinner that opens a select list (e.g. `lookandfeel.font`); confirm/OK/progress via the test helper (`dialog` param); assert `Window.IsActive(<name>)`, focus on a visible control, `press("Back")` closes it, `log_errors_since == []`; screenshot each.
- [ ] **Step 2:** Run → FAIL (screenshots exist but strict lint fails on files listed in `bespoke.txt`), i.e. add files to `bespoke.txt` first.
- [ ] **Step 3:** Rewrite the six dialogs: centered `surface_group` panel, corner 26, title `list_title`, rows 84 high, white-fill focus, buttons right-aligned.
- [ ] **Step 4:** Tests + strict lint pass; screenshots reviewed.
- [ ] **Step 5:** Commit "feat: Swiftly common dialogs".

### Task 6: Top bar, Home and More

**Files:**
- Modify (rewrite): `xml/Home.xml`; Create: `xml/Custom_1100_More.xml`; extend `Includes_Fusion.xml` with `TopBar(selected)`, `Rail(id, header, content, layout)`, `PosterTile`, `LandscapeTile`, `ProgressBar`
- Modify: Estuary's `DialogButtonMenu.xml` (power menu) styling only
- Test: `tests/test_home.py`

**Interfaces:**
- `TopBar(selected)`: grouplist 9000 at y=`edge_top`, x=`edge_page`, height `topbar_h`; wordmark label "Fusion" left; tabs Home(→`ActivateWindow(Home)`), Movies(`ActivateWindow(Videos,videodb://movies/titles/,return)`), TV Shows(`videodb://tvshows/titles/`), Search(`ActivateWindow(1101)`), More(`ActivateWindow(1100)`), Settings(`ActivateWindow(Settings)`); clock + power (`ActivateWindow(ShutdownMenu)`) right. `selected` = tab label id to mark.
- Rails content: 5100 `plugin://script.embuary.helper/?info=getinprogress` (mixed movies+episodes; confirm exact `info=` names from the helper's README in its addon folder), 5200 `...?info=getnextup`, 5300 `videodb://recentlyaddedmovies/`, 5400 `videodb://recentlyaddedepisodes/`, 5500 smart playlist `special://skin/playlists/unwatched_movies.xsp` (random, limit 20). Each rail `visible` only when its container `NumItems > 0`; each tile `onclick` opens info (`Action(Info)`).

- [ ] **Step 1: Test data:** via JSON-RPC set resume points on 2 movies and 2 episodes (`resume: {"position": 600, "total": 3600}`), and mark S01E01–E02 of one show watched. Record ids in `tests/fixtures/state.json`; fixture resets them at session end (`playcount 0`, `resume.position 0`).
- [ ] **Step 2: Failing tests** `test_home.py`:
  - `test_rails_populated`: on Home, `Container(5100).NumItems >= 4` and contains both a movie and an episode (`Container(5100).ListItem(n).DBType`), `Container(5200).NumItems >= 1` and its first item is S01E03 of the seeded show, `Container(5300).NumItems > 0`.
  - `test_empty_rails_hidden`: clear seeded state → `Control.IsVisible(5100) == False` and `Control.IsVisible(5200) == False`.
  - `test_tile_opens_info`: focus 5300, `press("Select")` → `window() == 12003`; Back → `window() == 10000`.
  - `test_tabs_reach`: each tab in 9000 activates the expected window (10025 with `Container.FolderPath` starting `videodb://movies`, `videodb://tvshows`, 1101, 1100, 10004).
  - `test_more_reaches_all`: from 1100, each item activates Music (10502), Add-ons (10040), Pictures (10002), TV (10700), Favourites (10060), Weather (12600), Files (10025 `sources://video/`).
- [ ] **Step 3:** Run → FAIL.
- [ ] **Step 4:** Implement per spec "Home" and "Navigation model": rails stack vertically with `rail_gap`, headers `section` font, tiles zoom 1.06 on focus (140 ms), progress bar at tile bottom (`accent` on `ring_track`), caption `S1 · E3` for episodes. Optional faint focused-fanart backdrop behind a skin setting `Skin.HasSetting(home_backdrop)` (default off).
- [ ] **Step 5:** Tests + strict lint pass. Screenshot compare with `swiftly-player/.github/images/home.png` / `01-continue.webp`.
- [ ] **Step 6:** Commit "feat: Swiftly home, top bar and More page".

### Task 7: Library views

**Files:**
- Modify (rewrite): `xml/MyVideoNav.xml`, `xml/View_50_List.xml`, Create `View_51_PosterGrid.xml`, `View_52_LandscapeGrid.xml`, `View_53_EpisodeList.xml`; remove Estuary's other `View_5x` includes from MyVideoNav (keep files only if other windows include them — lint `include-defined` decides)
- Test: `tests/test_library.py`

**Interfaces:**
- Consumes: `TopBar`, `PosterTile`, `LandscapeTile`, `ProgressBar`.
- Views: 51 poster grid 7 columns (movies, tvshows default), 52 landscape grid, 50 list (thumb, title, `year · runtime`, watched check), 53 episode list (still 448×252 left, "N. Title", runtime, 2-line plot, watched). Header: title + `Container.NumItems`.
- Select behavior: tile → Info for movies, shows, episodes (`<onclick>Action(Info)</onclick>` on the containers for those DBTypes; seasons and folders keep default select). If Kodi still runs its default action after the container onclick, set `myvideos.selectaction` = 2 ("Show information") via `Settings.SetSettingValue` in a skin `onload` only when the user enables `Skin.HasSetting(select_opens_info)` (default on) — the test decides which path is needed.

- [ ] **Step 1: Failing tests:**
  - `test_movies_default_view`: open movies → `Container.ViewMode` label is Poster grid and `Container.Viewmode` id 51.
  - `test_movie_select_opens_info`: Select on first movie → 12003, not playing (`Player.HasVideo` false).
  - `test_show_select_opens_info`, `test_episode_list_view`: navigate show → season → `Container.Content == episodes` and view id 53.
  - `test_view_switch_persists`: switch to 50 via `Container.SetViewMode(50)`, leave and return → still 50.
  - `test_missing_art_fallback`: clear one movie's poster via JSON-RPC (restore after), screenshot its tile; assert `ListItem.Art(poster)` empty and visually the fallback tile with title renders (screenshot reviewed).
- [ ] **Step 2:** Run → FAIL.
- [ ] **Step 3:** Implement.
- [ ] **Step 4:** Tests + strict lint pass; screenshots of movies grid, shows grid, list view, episode list reviewed.
- [ ] **Step 5:** Commit "feat: Swiftly library views".

### Task 8: Info dialog (movie, show, season, episode)

**Files:**
- Modify (rewrite): `xml/DialogVideoInfo.xml`; extend `Includes_Fusion.xml` with `Chip(label, color)`, `IconButton(id, icon, action)`, `CastRail`
- Test: `tests/test_info.py`

**Interfaces:**
- Consumes: `PrimaryButton`, `IconButton`, `Chip`, `ProgressBar`, `LandscapeTile`, `PosterTile`.
- Layout per spec "Info dialog": fanart hero height `hero_h` with `gradient_bottom`; title `title_large`; meta `year · duration · genres` `text_secondary`; chips: resolution (`badge_resolution`), HDR (`badge_range`), video codec (`badge_video`), audio (`badge_audio`), rating with star icon; primary button: "Resume at N min" when `ListItem.PercentPlayed > 0` (Kodi resume button id) else "Play" (play button id), progress bar + "N minutes left" under it when resuming; icon buttons: watchlist/favourite, trailer (visible only with `ListItem.Trailer`), mark watched toggle, ⋯ (context menu); plot 3 lines `body`, expands on select; director line; cast rail 50 (circle portraits via `circle.png` mask); rail 5000: seasons for tvshow (`videodb://tvshows/titles/<dbid>/`), episodes for season, "More like this" for movies if embuary helper offers similar (`?info=getsimilar&dbid=…&type=movie`), hidden when empty.
- Season item select → close dialog and `ActivateWindow(Videos,<season path>,return)`; episode select inside rail → that episode's Info.

- [ ] **Step 1: Failing tests:**
  - `test_movie_info_play_button`: open info on an unwatched movie → focused control is the play button, label contains "Play".
  - `test_movie_info_resume_button`: seeded in-progress movie → focused/visible resume button label contains "Resume at 10 min".
  - `test_show_info_seasons_rail`: show info → `Container(5000).NumItems == number of seasons` (from `VideoLibrary.GetSeasons`).
  - `test_specials_season_opens`: pick a show with season 0 (query via JSON-RPC; skip if none) → select Specials in 5000 → window 10025, path ends in `/0/`.
  - `test_long_title_truncates`: set a movie's title to 80 chars via `SetMovieDetails` (restore after), open info, screenshot; reviewer checks no overlap.
  - `test_more_button_opens_context`: focus ⋯, Select → `Window.IsActive(contextmenu)`.
  - `test_back_returns`: from Home rail and from Library, Back returns to the origin window.
- [ ] **Step 2:** Run → FAIL.
- [ ] **Step 3:** Implement.
- [ ] **Step 4:** Tests + strict lint pass; screenshots vs `swiftly-player/.github/images/detail.png` / `screens-movie.webp`.
- [ ] **Step 5:** Commit "feat: Swiftly info dialog".

### Task 9: Player OSD and seek bar

**Files:**
- Modify (rewrite): `xml/VideoOSD.xml`, `xml/DialogSeekBar.xml`; restyle (colors/fonts only) `VideoOSDSettings`, `DialogSubtitles`/audio select dialogs reached from OSD
- Test: `tests/test_osd.py`

**Interfaces:** OSD: `gradient_bottom` scrim; title (`list_title`) + `S1 · E3 · Episode title` or year (`caption`); `ProgressBar` full width at `edge_page` margins with elapsed/remaining `osd_time`; icon button row (circle, focused white with dark icon): skip back, play/pause, skip forward, subtitles, audio, chapters (visible with `Player.ChapterCount > 1`), settings. Seek bar dialog reuses the same bar + times.

- [ ] **Step 1: Failing tests:** start playback of the seeded movie (`Player.Open` with `movieid`), `press("Select")`/`Input.ShowOSD` → `Window.IsActive(videoosd)`; focus walk left/right over the button row hits ≥6 visible buttons; Select on play/pause toggles `Player.Paused`; `Input.ExecuteAction stepforward` shows `seekbar`; Back closes OSD; `Player.Stop` at teardown (restore resume point).
- [ ] **Step 2:** Run → FAIL.
- [ ] **Step 3:** Implement.
- [ ] **Step 4:** Tests + strict lint pass; screenshot over a real frame reviewed vs `player-landscape.png`.
- [ ] **Step 5:** Commit "feat: Swiftly player OSD".

### Task 10: Search

**Files:**
- Create: `xml/Custom_1101_Search.xml`; Test: `tests/test_search.py`

**Interfaces:** Edit control 9100 (top, under TopBar, `surface_control` pill, `rr16`); result rails 9110 movies (poster), 9120 shows (poster), 9130 episodes (landscape), each content `videodb://movies/titles/?xsp={"rules":{"and":[{"field":"title","operator":"contains","value":["$INFO[Control.GetLabel(9100).index(1)]"]}]},"type":"movies"}` (URL-encoded; equivalents for tvshows/episodes), rails hidden when empty, tiles → Info. Kodi refreshes containers when the label changes; if refresh-while-typing is unreliable, refresh on `onunfocus`/Down from 9100 (test decides).

- [ ] **Step 1: Failing tests:** `ActivateWindow(1101)`; `Input.SendText {"text": "<first word of a known movie title>", "done": true}`; `wait_for("Integer.IsGreater(Container(9110).NumItems,0)")`; first item title contains the text; text matching nothing → all three rails hidden and a "No results" label visible; Select on a result → 12003.
- [ ] **Step 2:** Run → FAIL.
- [ ] **Step 3:** Implement.
- [ ] **Step 4:** Tests + strict lint pass; screenshot reviewed.
- [ ] **Step 5:** Commit "feat: Swiftly search".

### Task 11: Inherited-window sweep and focus walk

**Files:**
- Create: `tests/test_inherited.py`, `tests/test_focus_walk.py`; Modify: whichever inherited Estuary XML/includes the sweep shows broken (colors/fonts/textures only, layouts untouched)

**Interfaces:** `tests/windows.txt` — the list of window names/ids to visit: settings sections (Settings, SystemSettings, PlayerSettings, MediaSettings, PVRSettings, ServiceSettings, InterfaceSettings, Profiles, SkinSettings, SystemInfo, EventLog, FileManager), add-on browser + add-on info, music nav, pictures, PVR guide/channels, favourites, weather, keyboard, numeric input, slider dialog, text viewer, splash/startup, ShutdownMenu.

- [ ] **Step 1: Tests:** `test_inherited`: for each entry, `ActivateWindow`, assert window active, `log_errors_since == []`, screenshot `screenshots/inherited/<name>.png`. `test_focus_walk`: for each bespoke window (Home, 10025 views 50–53, 12003 for movie/show/episode, 12901, 1100, 1101, six dialogs) press each arrow up to 15 times; after every press assert `Control.IsVisible(<focused id>)` and the focused id is not 0; then Back returns to the previous window.
- [ ] **Step 2:** Run; fix failures and any screenshot showing Estuary colors, non-Inter text, white-on-white or unreadable focus.
- [ ] **Step 3:** All tests pass; review the full `screenshots/inherited/` set once more.
- [ ] **Step 4:** Commit "fix: inherited windows follow Swiftly styles".

### Task 12: Packaging

**Files:**
- Create: `tools/build.sh`, `icon.png` (256×256: "F" wordmark on `surface_base` with teal accent — not Swiftly's icon), `fanart.jpg` (1920×1080 neutral), `tools/lucide/LICENSE`; Modify `addon.xml` (`<assets>` icon/fanart/screenshots, `<news>`)

- [ ] **Step 1:** `build.sh`: copies `addon.xml LICENSE.txt icon.png fanart.jpg colors fonts language media playlists xml extras` into `dist/skin.swift.fusion/`, zips to `dist/skin.swift.fusion-<version from addon.xml>.zip`. No tools/, tests/, docs/, screenshots/ inside.
- [ ] **Step 2: Test:** remove the symlink, `Addons` → install the zip on this Mac via `InstallFromZip` is UI-only: do it via the UI (Add-ons → Install from zip file) with `press()` steps or manually, then run the full suite against the installed copy: `.venv/bin/pytest -v` → all PASS.
- [ ] **Step 3:** Re-create the symlink for development; commit "chore: release packaging 0.1.0".
- [ ] **Step 4:** Hand the zip to the owner with Shield install steps (Settings → System → Add-ons → Unknown sources on; copy zip to Shield; Add-ons → Install from zip file; Interface → Skin → Swift Fusion). Shield check is the owner's.
