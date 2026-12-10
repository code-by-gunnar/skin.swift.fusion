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
    """Seeds watch state through JSON-RPC only and restores it from tests/fixtures/state.json."""

    def __init__(self, k):
        self.k = k

    def _episodes(self, show: str, count: int) -> list[int]:
        shows = self.k.rpc("VideoLibrary.GetTVShows", {"filter": {"field": "title", "operator": "is", "value": show}})
        sid = shows["tvshows"][0]["tvshowid"]
        eps = self.k.rpc("VideoLibrary.GetEpisodes", {
            "tvshowid": sid, "season": 1, "properties": ["episode"],
            "sort": {"method": "episode"}, "limits": {"start": 0, "end": count}})
        return [e["episodeid"] for e in eps["episodes"]]

    def seed(self):
        self.restore()  # a crashed earlier run may have left state behind
        movies = self.k.rpc("VideoLibrary.GetMovies", {
            "sort": {"method": "dateadded", "order": "descending"}, "limits": {"start": 0, "end": 2}})["movies"]
        watched = self._episodes(NEXT_UP_SHOW, 2)
        resumed = [self._episodes(s, 1)[0] for s in RESUME_SHOWS]
        state = {"movies": [m["movieid"] for m in movies], "episodes": resumed + watched}
        STATE.write_text(json.dumps(state, indent=2))
        # lastplayed decides order: the Next-up show is the most recent, so its episode leads that rail
        for i, mid in enumerate(state["movies"]):
            self.k.rpc("VideoLibrary.SetMovieDetails", {
                "movieid": mid, "resume": RESUME, "lastplayed": f"2026-12-0{i + 1} 20:00:00"})
        for i, eid in enumerate(resumed):
            self.k.rpc("VideoLibrary.SetEpisodeDetails", {
                "episodeid": eid, "resume": RESUME, "lastplayed": f"2026-12-0{i + 3} 20:00:00"})
        for i, eid in enumerate(watched):
            self.k.rpc("VideoLibrary.SetEpisodeDetails", {
                "episodeid": eid, "playcount": 1, "lastplayed": f"2026-12-0{i + 6} 20:00:00"})

    def restore(self):
        if not STATE.exists():
            return
        state = json.loads(STATE.read_text())
        clear = {"playcount": 0, "resume": {"position": 0, "total": 0}, "lastplayed": ""}
        for mid in state["movies"]:
            self.k.rpc("VideoLibrary.SetMovieDetails", {"movieid": mid, **clear})
        for eid in state["episodes"]:
            self.k.rpc("VideoLibrary.SetEpisodeDetails", {"episodeid": eid, **clear})
        STATE.unlink()


@pytest.fixture(scope="session")
def library(kodi):
    state = LibraryState(kodi)
    state.seed()
    yield state
    state.restore()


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
