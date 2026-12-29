# AGENTS.md

Guidance for coding agents working on **Swift Fusion** (`skin.swift.fusion`), a Kodi 21 (Omega) skin forked
from Estuary. The owner uses it daily on an NVIDIA Shield (local movie and TV library, Trakt for watched
state); development and tests run against Kodi 21 on a Mac.

## Owner rules (binding)

- **Keep standard Kodi behaviour.** Restyle, don't reinvent: never drop or move a Kodi function out of a
  remote's reach, never invent interactions (for example a context menu has no Cancel button). When
  restyling an Estuary window, keep Kodi's control ids and actions (sort 3, view 2, add-on browser 5/7/8/9...).
- **Never write Kodi databases.** Read and change library data only through JSON-RPC.
- **Never change the owner's watch history or favourites** in tests; seed through `tests/conftest.py`
  (`LibraryState`), which saves and writes back what it touched. If real history makes a test impossible,
  skip with the reason.
- No Swiftly name, logo or artwork. Inspiration from Arctic Fuse, Embuary or Eminence: layouts only, no code
  copied. Don't copy logo files from other skins or websites; the rating marks come from the owner's sheet
  `tools/assets/rating_logos.png`.
- Plan before structural changes; ask before deleting files or anything outward-facing (pushes, releases).

## Layout

| Path | What |
|---|---|
| `addon.xml` | metadata, version, the skin plus a `pluginsource` (`scripts/plugin.py`) |
| `xml/` | windows and includes. Fusion's own: `Includes_Fusion.xml`, `Includes_Views.xml`, `Constants.xml`, `View_5x`/`View_6x`/`View_520`, `Custom_112x` (More, Search, Favourites), Home, Settings, info page |
| `colors/defaults.xml` | colour tokens (`surface_base`, `accent`, `text_primary`...) |
| `scripts/` | `info.py` (info page helper), `search.py`, `plugin.py` (Next up, Favourites by kind) |
| `media/` | textures; `media/fusion/`, `media/Default*.png`, `media/icons/settings/` are **generated** |
| `tools/make_textures.py` | draws every generated texture (Lucide glyphs in `tools/lucide/`, rating sheet in `tools/assets/`) |
| `tools/lint.py` | static lint; strict rules for the files listed in `tools/bespoke.txt` |
| `tools/kodi.py` | JSON-RPC harness for the live Kodi (raw TCP 9090) |
| `tools/build.sh` | `dist/skin.swift.fusion-<version>.zip` from the last commit (git archive), `media/` packed into `media/Textures.xbt` |
| `tools/make_texturepacker.sh` | builds Kodi 21's TexturePacker into `.cache/` (run once before `tools/build.sh`) |
| `tools/make_repo.py` | builds the update site (branch `gh-pages`) from the release zip; `tools/repository/` is the add-on users install once |
| `tests/` | pytest suite (static checks and live Kodi tests), `windows.txt` for inherited windows |
| `resources/` | add-on icon and screenshots (also used by README.md) |

## Conventions

- **One source of truth.** Sizes are `Constants.xml` constants, colours are tokens, shared layout is an
  include. No colour literals, raw fonts or magic numbers in strict files (lint enforces this).
- New Fusion XML files go into `tools/bespoke.txt` so strict lint applies.
- Generated textures: edit `tools/make_textures.py`, run it, commit the PNGs; `--check` must pass.
- Strings live in `language/resource.language.en_gb/strings.po` (skin ids 31000-32999).
- Comments say what a block does and why, in plain words.
- Commit messages: `feat:` / `fix:` / `test:` with a body explaining the why; end with the attribution line
  the session asks for.

## Testing

Kodi must be running on the Mac with JSON-RPC (TCP 9090) and the dev helper `script.fusion.testhelper`
(`tests/testhelper/`, symlinked into Kodi's add-ons, never packaged). The skin folder in Kodi's add-ons is a
symlink to this repo; `tools/kodi.py reload_skin()` picks up XML changes.

```sh
.venv/bin/python tools/lint.py
.venv/bin/python tools/make_textures.py --check
.venv/bin/python -m pytest -q            # ~10 min; Kodi must start on Home
.venv/bin/python -m pytest -q tests/test_info.py -k ratings   # focused runs while working
```

Before a run: Kodi on Home, and every library folder on its default view (movies, shows, seasons, sets: Poster
grid 51; episodes: Episodes 53). Kodi remembers the view per folder path, including filtered paths and
`.../<season>/?tvshowid=N`; reset any you switched while checking screenshots. `test_library` only knows
views 50-57 and fails with "visible views []" otherwise.

## Kodi gotchas learned here

- Include params need a `<definition>`; a param default cannot reference another param.
- `$VAR` takes no prefix/postfix; `String.IsEmpty($VAR[...])` is unreliable: use an expression.
- `Control.IsVisible(id)` ignores a hidden parent group.
- Hidden containers don't load their content: show/hide rows from counts (Favourites uses window properties).
- Builtins sent through the helper run asynchronously; navigate with key presses when order matters, and
  wait out a window's open animation (Kodi drops keys during it).
- `ActivateWindow(Videos, path, return)` is ignored while Videos is open, and resumes the current folder when
  `path` is the node's start folder (see `TopBarTab`).
- Conditions on multiple `onclick`s are evaluated just before each action runs.
- Library lists carry only the default rating; all ratings exist on the info page's item.
- Fading a backdrop together with its gradients shows the art's hard edge mid-fade: fade the art only.

## Releasing

Bump `version` in `addon.xml`, add a `changelog.txt` entry, commit, run `tools/build.sh`, install the zip on
the Shield (Add-ons → Install from zip file). `tests/test_build.py` checks the zip's contents.

Every version that goes to `main` is also published on GitHub, in the same step as the push (owner's
approval covers both): build the zip from the release commit on `main`, tag it `v<version>`, push the tag,
and `gh release create v<version> dist/skin.swift.fusion-<version>.zip --title "Swift Fusion <version>"`
with that version's `changelog.txt` lines as notes and the install steps of the 1.0.0 release. Check
`gh release list` against the `changelog.txt` versions afterwards; none may be missing.

Then put the version on the update site, or nobody gets it automatically (Kodi reads GitHub Pages, branch
`gh-pages`, folder `omega/`). Use the exact zip of the GitHub release, and only after the owner has tried it on
the Shield: everyone who installed from the repository gets it within a day.

```sh
git fetch origin gh-pages
[ -d .cache/gh-pages ] || git worktree add .cache/gh-pages gh-pages
git -C .cache/gh-pages pull --ff-only
gh release download v<version> -D .cache/release --clobber
tools/make_repo.py .cache/gh-pages --skin-zip .cache/release/skin.swift.fusion-<version>.zip
git -C .cache/gh-pages add -A && git -C .cache/gh-pages commit -m "Swift Fusion <version>" && git -C .cache/gh-pages push
```

Never install or update the skin through the Mac's own Kodi: its `addons/skin.swift.fusion` is a link to this
repo, so Kodi would write over the source. Try updates in a second Kodi with its own `HOME` and JSON-RPC port.

The zip ships `media/` packed (`Textures.xbt`): updating the skin in use, Kodi unloads it until every file is
written, so hundreds of loose images meant a long grey screen on the Shield. Never reach skin images by a file
path (`special://skin/media/...`); use paths relative to `media/`, which Kodi resolves from the XBT.
