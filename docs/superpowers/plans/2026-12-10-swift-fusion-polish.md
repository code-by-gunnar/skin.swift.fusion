# Swift Fusion Polish Round Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Apply the owner's review feedback (spec Addendum 1), finish the inherited-window sweep, then package.

**Architecture:** Same skin, same harness. Every change goes through the shared tokens/constants/includes; bespoke files stay strict-lint clean; behaviour is proven against the live Kodi on this Mac via `tools/kodi.py`; looks are proven by screenshots compared with Swiftly and the Arctic Fuse reference shots.

**Tech Stack:** Kodi 21 skin XML, Python 3 + pytest harness, `script.embuary.helper`, skin scripts in `scripts/`.

**Spec:** `docs/superpowers/specs/2026-12-10-swift-fusion-skin-design.md` (Addendum 1 is binding for this plan)

## Global Constraints

- **Owner rule:** keep Kodi's standard TV behaviour. Restyle, but don't invent or add functionality that breaks from how Kodi on a TV behaves (e.g. context menus have no Cancel button; use Kodi's own dialogs and flows).
- Everything in the original plan's Global Constraints (`docs/superpowers/plans/2026-12-10-swift-fusion-skin.md`) still binds, with these corrections: More = window 1120, Search = window 1121; `myvideos.selectaction` = 3 on this Mac (owner-approved).
- Inspiration only: Arctic Fuse screenshots (`~/git_repo/kodi-arctic-fuse/*.jpeg`) and Embuary's view layouts are references; copy no code, art or text from either.
- Leftover test watch-state on the Mac is wanted by the owner — tests may seed/restore their own items but must not clear the existing in-progress/watched items (The Last Temptation of Becky, Whalefall, Shōgun 1x01, Silo 1x01, two watched episodes).
- No new Kodi user settings changes. `<viewstates>` side effects from view tests remain accepted.
- Commits end with `Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>`; push `build/v0.1` to `origin` after each completed task.

## Review Focus

1. Add-on dialogs vary wildly (Gismeteo, any add-on settings): long category lists, many buttons, custom button labels — DialogAddonSettings must stay readable and navigable with 1–6 categories and 2–4 buttons. Test in P2.
2. Weather not configured / add-on removed: top-bar weather must hide cleanly, no empty icon or "°" alone. Test in P4.
3. Views with missing data (no plot, no banner art, no fanart): every new view falls back to text/neutral tiles, never a hole. Test in P6.
4. Very wide or very tall fanart on the detail page: backdrop must never cover the text column unreadably. Screenshot check in P3 with two differently shaped fanarts.
5. View switching across content types: a view chosen for movies must not be offered where it can't render (e.g. Banner list for movies without banners, any poster view for files). Test in P6.

---

### Task 1: Finish the inherited-window sweep (original Task 11)

**Files:** whatever the original Task 11 brief and its carry-over list name; starting point is commit `9f6ca9e` (partial, unreviewed).
**Interfaces:** Consumes everything; produces `tests/test_inherited.py`, `tests/test_focus_walk.py`, `tests/windows.txt` complete and green.

- [ ] **Step 1:** Read `9f6ca9e`'s diff and the original Task 11 brief + carry-over items 1–9 (in the dispatch). List what is done vs. not.
- [ ] **Step 2:** Complete the remaining carry-over items (flaky `test_more_reaches_all[addons]`, flaky `test_skin_loads` texture-cleanup warning, MyWeather focus error, focused-rail-becomes-empty walk, orphan View_501/502 removal, remaining windows).
- [ ] **Step 3:** Full suite twice in a row → all pass both times; lint clean.
- [ ] **Step 4:** Commit "fix: inherited windows follow Swiftly styles"; push.

### Task 2: Add-on settings and weather window (Addendum items 2, 9)

**Files:** Modify `xml/DialogAddonSettings.xml`, `xml/DialogSettings.xml` (and their shared Estuary includes), `xml/MyWeather.xml`; Test `tests/test_addon_dialogs.py`.
**Interfaces:** Consumes SecondaryButton/PrimaryButton sizes (`button_h`), DialogPanel, inherited row focus (`surface_focus`).

- [ ] **Step 1: Failing tests:** open Gismeteo's settings (`Addon.OpenSettings(weather.gismeteo)` via test helper builtin): assert buttons OK/Cancel/Defaults each have height == `button_h` (read `Control.GetLabel`/position via screenshot + a lint-style XML assertion that the button includes use `button_h`), category list selected-unfocused uses `surface_focus` (XML assertion), Back closes. MyWeather: focus the summary card, screenshot; XML assertion that its focused label colour is `text_on_focus` when the focus fill is `focus_fill` (or the fill is `surface_focus`).
- [ ] **Step 2:** Run → FAIL.
- [ ] **Step 3:** Implement: compact right-hand button column (button_h, SecondaryButton style), category list = inherited row focus/selected states, panel per DialogPanel. Weather card focus fixed.
- [ ] **Step 4:** Tests pass; screenshots `p2-gismeteo-settings.png`, `p2-weather-focus.png` reviewed vs owner's screenshot.
- [ ] **Step 5:** Commit; push.

### Task 3: Detail page backdrop and centred ⋯ menu (Addendum items 1, 7)

**Files:** Modify `xml/DialogVideoInfo.xml`, `xml/Includes_Fusion.xml` (hero include), `xml/Constants.xml` (`hero_art_w`, `hero_art_h`), `scripts/info.py` (menu position) or `xml/DialogContextMenu.xml`; Test `tests/test_info.py`.

- [ ] **Step 1: Failing tests:** `test_backdrop_geometry` — XML assertion that the fanart image is right-anchored with width `hero_art_w` (= 1280) and height `hero_art_h` (= 720) and both `gradient_left` and `gradient_bottom` scrims tinted `surface_base` over it; `test_more_menu_centred` — open ⋯ on a movie, assert the context menu's panel is horizontally centred (screenshot + `Control.GetLabel` of the dialog's position var or an XML/visible-condition assertion that the Info-originated menu uses the centred placement).
- [ ] **Step 2:** Run → FAIL.
- [ ] **Step 3:** Implement: fanart anchored top-right (right 0, top 0, 1280×720 with `aspectratio scale` + left/bottom fades), text column unchanged; ⋯ menu opens centred (if Kodi positions DialogContextMenu at focus, use a `select` dialog from info.py instead — `xbmcgui.Dialog().contextmenu` positions at focus, `Dialog().select` is centred — pick the centred one and keep the same entries).
- [ ] **Step 4:** Tests pass; screenshots for a wide and a tall fanart movie (`p3-backdrop-a.png`, `p3-backdrop-b.png`), `p3-more-menu.png`; compare with Arctic Fuse `Cnjbn1f.jpeg` and Swiftly detail.
- [ ] **Step 5:** Commit; push.

### Task 4: Top-bar weather and centred search (Addendum items 3, 5)

**Files:** Modify `xml/Includes_Fusion.xml` (FusionTopBar), `xml/Custom_1121_Search.xml`, `xml/Constants.xml`; Test `tests/test_home.py`, `tests/test_search.py`.

- [ ] **Step 1: Failing tests:** with Gismeteo configured, top bar shows a weather group (icon `Weather.ConditionsIcon`, label `Weather.Temperature`) visible only when `!String.IsEmpty(Weather.Temperature)` and `Weather.IsFetched`; a test that toggles the condition false (e.g. via `Skin.SetBool(fusion_test_noweather)` guard only in tests is NOT allowed — instead assert the visible condition text in XML and screenshot both states by temporarily disabling the weather add-on with `Addons.SetAddonEnabled` and re-enabling it in teardown); search field centred: XML assertion left = (1920 − `detail_w`)/2 via a named constant `search_left`.
- [ ] **Step 2:** Run → FAIL.
- [ ] **Step 3:** Implement: weather group before the clock (icon `check_size`, temperature `clock` font, `text_secondary`); search field centred, rails unchanged.
- [ ] **Step 4:** Tests pass; screenshots `p4-topbar-weather.png`, `p4-topbar-noweather.png`, `p4-search-centred.png`.
- [ ] **Step 5:** Commit; push.

### Task 5: Landscape grid 4-up and episode-list back item (Addendum items 6, 8)

**Files:** Modify `xml/View_52_LandscapeGrid.xml`, `xml/View_53_EpisodeList.xml`, `xml/Includes_Fusion.xml` (ParentFolderButton use), `xml/Constants.xml` (`grid_landscape_w` = 410, `grid_landscape_h` = 231); Test `tests/test_library.py`.

- [ ] **Step 1: Failing tests:** landscape grid shows 4 columns (`Container(52).NumItems ≥ 4` and focus Right ×3 stays on row 1 — `Container(52).Row` unchanged — Right ×4 moves to row 2 or stops); episode list: no ".." tile at the top of the list (assert first item of view 53 when entering a season is not `ListItem.IsParentFolder`, Back still goes up).
- [ ] **Step 2:** Run → FAIL.
- [ ] **Step 3:** Implement: 4 × 410 + 3 × gap fills `1920 − 2×edge_page`; tile layout reused with the grid size params. Episode list: hide the parent item in view 53 (Back is the way up; matches Swiftly) — skin-side by a zero-height layout for `ListItem.IsParentFolder` via a per-item visible condition, plus `fusion_skip_parent` keeps focus off it.
- [ ] **Step 4:** Tests pass; screenshots `p5-landscape-4up.png`, `p5-episode-list.png`.
- [ ] **Step 5:** Commit; push.

### Task 6: Embuary-style views (Addendum item 4)

**Files:** Create `xml/View_54_PosterList.xml`, `xml/View_55_BigPosterWall.xml`, `xml/View_56_InfoWall.xml`, `xml/View_57_BannerList.xml`; Modify `xml/MyVideoNav.xml` (`<views>` + includes), `xml/Includes_Fusion.xml` (shared detail panel include `FocusedItemDetails` used by 54 and 56), `xml/Constants.xml`, `tools/bespoke.txt`; Test `tests/test_views.py`.
**Interfaces:** View ids 54–57 (viewtype names unique, not `list`); allowed content: 54 movies/tvshows/sets/seasons, 55 movies/tvshows/sets, 56 movies/tvshows/sets, 57 tvshows only (and only when banners exist — `!String.IsEmpty(Container.ListItem.Art(banner))` on the first item is not reliable, so allow for tvshows and fall back per item to a landscape/title tile when an item has no banner).

- [ ] **Step 1: Failing tests:** for each view: `Container.SetViewMode(N)` on movies (or shows for 57) → `Container.ViewMode` equals the view's label and focus visible; 57 not selectable on movies (`Container.SetViewMode(57)` leaves the view unchanged); details panel in 54/56 shows `ListItem.Title`, year · runtime, plot of the focused item (assert `Control.GetLabel` of named label ids); missing art fallback (clear a poster/banner via JSON-RPC, restore after) renders the title tile; switch back to the original view in teardown.
- [ ] **Step 2:** Run → FAIL.
- [ ] **Step 3:** Implement the four views in Swiftly style (tokens, PosterTile/LandscapeTile reuse, `FocusedItemDetails` shared by 54/56; 56 shows the focused item's fanart top-right like P3's hero, using the same include).
- [ ] **Step 4:** Tests pass; screenshots `p6-view-54.png` … `p6-view-57.png` and a missing-art one; compare with Arctic Fuse `Cnjbn1f.jpeg` for 56.
- [ ] **Step 5:** Commit; push.

### Task 7: Packaging (original Task 12)

As original plan Task 12, plus: include `scripts/`; exclude `tests/`, `tools/`, `docs/`, `screenshots/`, `.superpowers/`, `xml/Custom_1199_LogProbe.xml`, `requirements-dev.txt`; Shield install notes say "Settings → Media → Videos → Default select action = Show information" is offered by the skin on first launch.

- [ ] **Step 1:** Test `tests/test_build.py`: run `tools/build.sh`; assert zip exists, contains `addon.xml`, `scripts/info.py`, `scripts/search.py`, `fonts/OFL.txt`, `media/fusion/`, and contains none of the excluded paths.
- [ ] **Step 2:** Run → FAIL; implement `tools/build.sh`, icon/fanart (neutral, no Swiftly art; final logo comes later).
- [ ] **Step 3:** Tests pass; install the zip on this Mac via Kodi's install-from-zip (or document the manual step), run the suite against the installed copy; restore the symlink.
- [ ] **Step 4:** Commit; push; hand over the zip path and Shield steps.

### Task 8: Fusion logo (Addendum item 11) — deferred

Not planned here: needs the owner's direction first. Raised after P7.
