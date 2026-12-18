import json
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "tools"))

import pytest

STATE = Path(__file__).resolve().parent / "fixtures" / "state.json"
NEXT_UP_SHOW = "Andor"  # S01E01-E02 watched -> Next up is S01E03
RESUME_SHOWS = ("Shōgun", "Silo")  # S01E01 of each gets a resume point
RESUME = {"position": 600, "total": 3600}
MOVIE_PROPS = ["title", "playcount", "resume", "lastplayed"]


@pytest.fixture(scope="session")
def kodi():
    import kodi as k

    k.use_skin("skin.swift.fusion")
    yield k
    if os.environ.get("FUSION_RESTORE") == "1":
        k.use_skin("skin.estuary")


class LibraryState:
    """Seeds watch state through JSON-RPC only. What the seeded items held before (the owner keeps
    watch state on some of them) is saved to tests/fixtures/state.json first and written back exactly
    at the end of the session, or at the start of the next one if a run crashed."""

    WATCH = ["playcount", "resume", "lastplayed"]

    def __init__(self, k):
        self.k = k

    def _episodes(self, show: str, count: int) -> list[int]:
        shows = self.k.rpc("VideoLibrary.GetTVShows", {"filter": {"field": "title", "operator": "is", "value": show}})
        sid = shows["tvshows"][0]["tvshowid"]
        eps = self.k.rpc("VideoLibrary.GetEpisodes", {
            "tvshowid": sid, "season": 1, "properties": ["episode"],
            "sort": {"method": "episode"}, "limits": {"start": 0, "end": count}})
        return [e["episodeid"] for e in eps["episodes"]]

    def _get(self, kind: str, item: int) -> dict:
        got = self.k.rpc(f"VideoLibrary.Get{kind}Details", {f"{kind.lower()}id": item, "properties": self.WATCH})
        d = got[f"{kind.lower()}details"]
        return {"playcount": d["playcount"], "lastplayed": d["lastplayed"],
                "resume": {"position": d["resume"]["position"], "total": d["resume"]["total"]}}

    def _set(self, kind: str, item: int, values: dict):
        self.k.rpc(f"VideoLibrary.Set{kind}Details", {f"{kind.lower()}id": item, **values})

    def begin(self):
        self.put_back()  # a crashed earlier run may have left its seed behind
        movies = self.k.rpc("VideoLibrary.GetMovies", {
            "sort": {"method": "dateadded", "order": "descending"}, "limits": {"start": 0, "end": 2}})["movies"]
        self.watched = self._episodes(NEXT_UP_SHOW, 2)
        self.resumed = [self._episodes(s, 1)[0] for s in RESUME_SHOWS]
        self.movies = [m["movieid"] for m in movies]
        # any other item in progress would also sit in Continue watching: set aside for the session too
        # (the newest movies change whenever the library is updated)
        inprogress = {"field": "inprogress", "operator": "true", "value": ""}
        self.other_movies = [m["movieid"] for m in self.k.rpc("VideoLibrary.GetMovies", {"filter": inprogress})
                             .get("movies", []) if m["movieid"] not in self.movies]
        self.other_episodes = [e["episodeid"] for e in self.k.rpc("VideoLibrary.GetEpisodes", {"filter": inprogress})
                               .get("episodes", []) if e["episodeid"] not in self.resumed + self.watched]
        before = {"Movie": {m: self._get("Movie", m) for m in self.movies + self.other_movies},
                  "Episode": {e: self._get("Episode", e)
                              for e in self.resumed + self.watched + self.other_episodes}}
        STATE.write_text(json.dumps(before, indent=2))
        self.seed()

    def seed(self):
        self.clear()
        # lastplayed decides order: the Next-up show is the most recent, so its episode leads that rail
        for i, mid in enumerate(self.movies):
            self._set("Movie", mid, {"resume": RESUME, "lastplayed": f"2026-12-0{i + 1} 20:00:00"})
        for i, eid in enumerate(self.resumed):
            self._set("Episode", eid, {"resume": RESUME, "lastplayed": f"2026-12-0{i + 3} 20:00:00"})
        for i, eid in enumerate(self.watched):
            self._set("Episode", eid, {"playcount": 1, "lastplayed": f"2026-12-0{i + 6} 20:00:00"})

    def clear(self):
        """No watch state on the seeded items (empty Continue watching / Next up)."""
        clear = {"playcount": 0, "resume": {"position": 0, "total": 0}, "lastplayed": ""}
        for mid in self.movies + self.other_movies:
            self._set("Movie", mid, clear)
        for eid in self.resumed + self.watched + self.other_episodes:
            self._set("Episode", eid, clear)

    def put_back(self):
        """Writes back what the seeded items held before the session, exactly."""
        if not STATE.exists():
            return
        before = json.loads(STATE.read_text())
        for kind in ("Movie", "Episode"):  # older runs wrote a different format: nothing to put back
            for item, values in before.get(kind, {}).items():
                self._set(kind, int(item), values)
                assert self._get(kind, int(item)) == values, (kind, item)
        STATE.unlink()


@pytest.fixture(scope="session")
def library(kodi):
    state = LibraryState(kodi)
    state.begin()
    yield state
    state.put_back()


class Restore:
    """Reads a movie's watch state (and title) first and writes it back afterwards."""

    def __init__(self, kodi, movieid):
        self.kodi, self.id = kodi, movieid
        self.before = kodi.rpc("VideoLibrary.GetMovieDetails", {"movieid": movieid, "properties": MOVIE_PROPS})["moviedetails"]

    def __call__(self):
        b = self.before
        self.kodi.rpc("VideoLibrary.SetMovieDetails", {
            "movieid": self.id, "title": b["title"], "playcount": b["playcount"],
            "lastplayed": b["lastplayed"], "resume": {"position": b["resume"]["position"], "total": b["resume"]["total"]}})
        after = self.kodi.rpc("VideoLibrary.GetMovieDetails", {"movieid": self.id, "properties": MOVIE_PROPS})["moviedetails"]
        assert after == b, (after, b)


def _spans(values, colour, gap=40):
    """Runs of `colour` along one pixel line; text inside the panel leaves gaps shorter than `gap`."""
    xs = [i for i, v in enumerate(values) if v == colour]
    assert xs, "context menu panel not found"
    spans, start = [], xs[0]
    for prev, x in zip(xs, xs[1:] + [None]):
        if x is None or x - prev > gap:
            spans.append((start, prev))
            start = x
    return max(spans, key=lambda sp: sp[1] - sp[0])


PANEL = (0x13, 0x13, 0x14)  # surface_group: the only large area of that exact grey


def panel_span(shot, x):
    """Top and bottom (fractions of the height) of the surface_group panel down column x (fraction of
    the width); the focused row's highlight may interrupt it for a whole row (row_h of 1080)."""
    from PIL import Image
    img = Image.open(shot).convert("RGB")
    w, h = img.size
    col = round(x * w)
    top, bottom = _spans(list(img.crop((col, 0, col + 1, h)).getdata()), PANEL, gap=h * 90 // 1080)
    return top / h, bottom / h


def assert_menu_centred(shot):
    """Kodi's context menu panel (surface_group, 131314: the only large area of that exact grey) sits in
    the middle of the screen, across and down, wherever the control it was opened from is."""
    from PIL import Image
    img = Image.open(shot).convert("RGB")
    w, h = img.size
    # across the middle a short menu's focused button (ctx_list_w of 1920) may split the grey into its margins
    lo, hi = _spans(list(img.crop((0, h // 2, w, h // 2 + 1)).getdata()), PANEL, gap=w * 500 // 1920)
    across = (lo + hi) / 2 / w
    top, bottom = panel_span(shot, across)
    down = (top + bottom) / 2
    assert abs(across - 0.5) < 0.04, f"panel centre at {across:.2f} of the width"
    assert abs(down - 0.5) < 0.04, f"panel centre at {down:.2f} of the height"
    return top, bottom
