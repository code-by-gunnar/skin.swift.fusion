# Swift Fusion

A calm, poster-led skin for **Kodi 21 (Omega)**, built for watching a local movie and TV library from the
couch with a TV remote. Swift Fusion is a fork of Estuary, Kodi's default skin, restyled in a dark,
media-first design. Every Kodi function stays where a remote can reach it.

## Screenshots

| | |
|---|---|
| ![Home](resources/screenshot-01.jpg) **Home**: the spotlight on the selected title, over Continue watching, Next up and recently added rows | ![Movies](resources/screenshot-02.jpg) **Movies**: poster grid with watched marks, teal focus glow and Update library |
| ![Info page](resources/screenshot-03.jpg) **Info page**: logo, ratings by source, play and quick actions, more like this | ![Media info](resources/screenshot-04.jpg) **Media info**: list with the focused title's art and details |
| ![Episodes](resources/screenshot-05.jpg) **Episodes**: numbered episodes with stills and plot | ![Search](resources/screenshot-06.jpg) **Search**: results while you type |
| ![More](resources/screenshot-07.jpg) **More**: every other Kodi section | ![Media info 3](resources/screenshot-08.jpg) **Media info 3**: TV show banners with poster, fanart and details |

## Features

- **Home**: a spotlight shows the selected title over its backdrop, with its logo, plot, badges for resolution,
  HDR and Atmos or DTS:X, rating and end time, for every row: Continue watching, Next up, Recently added movies
  and episodes, Unwatched movies. Long plots scroll slowly. Next up never repeats an episode that is already in
  Continue watching. Empty rows hide.
- **Home screen settings**: turn title logos, badges, plot scrolling and each row on or off (Settings → Interface
  → Skin → Configure skin).
- **Quick reach in the library**: Right goes to the View button and Left to the top menu, without climbing to the
  top of a long list.
- **Library views**: Poster grid, Landscape grid, Episodes, List, Big list, Banners, Seasons, Sets, and the
  Media info family (Media info 1-3, Poster list, Info list, Fanart list).
- **Watched state everywhere**: a check when watched, a half-filled circle when in progress or partly
  watched, a crossed-out eye when unwatched, in front of row titles and on library tiles.
- **Episodes numbered alike** in every view ("03. Reckoning").
- **Info page**: the title's logo over its backdrop, age rating, resolution, HDR and codecs by name (Dolby
  Digital+ Atmos, DTS-HD MA, H.264, HEVC...), the IMDb, Rotten Tomatoes and TMDB ratings with their marks,
  resume, watched, favourite and the ⋯ menu, then seasons or episodes, more like this and the cast.
- **Search** across movies, shows and episodes as you type.
- **Favourites** in rows by kind (movies, shows, episodes, other), with their library art.
- **More, Settings, Programs and Add-ons** as card screens; dialogs, keyboard and number pad reworked to fit.
- **Built-in weather icon pack** (or any installed resource.images.weathericons pack).

## Install

With automatic updates (recommended):

1. In Kodi: Settings → System → Add-ons → enable **Unknown sources**.
2. Download the repository zip from <https://code-by-gunnar.github.io/skin.swift.fusion/> and install it:
   Add-ons → **Install from zip file**. Or add that address as a source in Kodi's file manager and pick the zip
   there.
3. Add-ons → **Install from repository** → Swift Fusion repository → Look and feel → Skin → **Swift Fusion** →
   Install. Kodi installs the one dependency, `script.embuary.helper`, from the official Kodi repository.
4. Settings → Interface → Skin → **Swift Fusion**.
5. On first start the skin offers its recommended setting once: Select on a library item opens its details.

Kodi checks for new versions about once a day and installs them by itself (Settings → System → Add-ons →
Updates). Already installed the skin from a zip? Do steps 2 and 3 once: Kodi only updates an add-on from the
repository it was installed from. Settings are kept.

Without updates: install a `skin.swift.fusion-<version>.zip` from the
[releases](https://github.com/code-by-gunnar/skin.swift.fusion/releases) with Install from zip file.

To build the zip yourself: `tools/build.sh` (writes `dist/skin.swift.fusion-<version>.zip` from the last commit,
with `media/` packed into `Textures.xbt`). Once, first: `tools/make_texturepacker.sh` builds Kodi's TexturePacker
(needs Homebrew `cmake pkgconf lzo libpng giflib jpeg-turbo`).

Requires Kodi 21 (Omega). Made for 1080p and 4K TVs (NVIDIA Shield in daily use).

## Development

See [AGENTS.md](AGENTS.md) for the layout, conventions and the test setup (pytest against a live Kodi over
JSON-RPC).

```sh
python3 -m venv .venv && .venv/bin/pip install -r requirements-dev.txt
.venv/bin/python tools/lint.py                 # static checks
.venv/bin/python tools/make_textures.py --check  # generated textures up to date
.venv/bin/python -m pytest -q                  # needs Kodi running with JSON-RPC on port 9090
```

## Credits and licences

- Based on **Estuary** by phil65 and Ichabod Fletchman (Team Kodi): code GPL-2.0, artwork CC BY-SA 4.0
  (see `LICENSE.txt`).
- Icons drawn from **Lucide** (ISC, `LICENSE-lucide.txt` in the package, `tools/lucide/LICENSE` here).
- Font **Inter** (SIL Open Font License, `fonts/OFL.txt`).
- The IMDb, Rotten Tomatoes and TMDB marks are greyscale versions of those services' logos, shown only to
  name where a rating comes from; the names and logos belong to their owners.
- Uses **script.embuary.helper** for some library lists.
