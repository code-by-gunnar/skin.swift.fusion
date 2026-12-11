"""The skin's own list source: plugin://skin.swift.fusion/?info=<name> (addon.xml, xbmc.python.pluginsource).

  nextup   one episode per show being watched, most recently played show first: the episode after the
           last one played. A show whose last played episode is still in progress is left out: that
           episode is already in Continue watching, so listing it here would show it twice.

Read through JSON-RPC only, never the database directly.
"""
import json
import sys
from urllib.parse import parse_qsl

import xbmc
import xbmcgui
import xbmcplugin

SHOW_LIMIT = 25
EPISODE_PROPS = ["title", "plot", "season", "episode", "showtitle", "tvshowid", "file", "art", "runtime",
                 "rating", "firstaired", "playcount", "resume", "lastplayed", "streamdetails"]


def rpc(method, **params):
    reply = json.loads(xbmc.executeJSONRPC(json.dumps(
        {"jsonrpc": "2.0", "id": 1, "method": method, "params": params})))
    if "error" in reply:
        xbmc.log(f"skin.swift.fusion plugin.py: {method} {params}: {reply['error']}", xbmc.LOGERROR)
        return {}
    return reply.get("result") or {}


def in_progress(episode):
    return episode["resume"]["position"] > 0


def next_episode(tvshowid):
    """The episode after the last played one (season order, specials left out), or None when the last
    played episode is still in progress or nothing is left to watch."""
    episodes = rpc("VideoLibrary.GetEpisodes", tvshowid=tvshowid, properties=EPISODE_PROPS,
                   sort={"method": "episode", "order": "ascending"},
                   filter={"field": "season", "operator": "greaterthan", "value": "0"}).get("episodes", [])
    episodes.sort(key=lambda e: (e["season"], e["episode"]))
    played = [e for e in episodes if e["lastplayed"]]
    if not played:
        return None
    last = max(played, key=lambda e: e["lastplayed"])
    if in_progress(last) and not last["playcount"]:
        return None
    after = episodes[episodes.index(last) + 1:]
    unwatched = [e for e in after if not e["playcount"]] or [e for e in episodes if not e["playcount"]]
    if not unwatched or in_progress(unwatched[0]):
        return None
    return unwatched[0]


def list_item(episode):
    item = xbmcgui.ListItem(episode["title"], offscreen=True)
    tag = item.getVideoInfoTag()
    tag.setDbId(episode["episodeid"])
    tag.setMediaType("episode")
    tag.setTitle(episode["title"])
    tag.setTvShowTitle(episode["showtitle"])
    tag.setSeason(episode["season"])
    tag.setEpisode(episode["episode"])
    tag.setPlot(episode["plot"])
    tag.setDuration(episode["runtime"])
    tag.setRating(episode["rating"])
    tag.setFirstAired(episode["firstaired"])
    tag.setPlaycount(episode["playcount"])
    tag.setLastPlayed(episode["lastplayed"])
    tag.setPath(episode["file"])
    for stream in episode["streamdetails"].get("video", [])[:1]:
        tag.addVideoStream(xbmc.VideoStreamDetail(width=stream["width"], height=stream["height"],
                                                  codec=stream["codec"], duration=stream["duration"],
                                                  hdrtype=stream.get("hdrtype", "")))
    for stream in episode["streamdetails"].get("audio", [])[:1]:
        tag.addAudioStream(xbmc.AudioStreamDetail(channels=stream["channels"], codec=stream["codec"],
                                                  language=stream["language"]))
    item.setArt(episode["art"])
    item.setProperty("TvShowDBID", str(episode["tvshowid"]))
    return item


def nextup(handle):
    shows = rpc("VideoLibrary.GetTVShows", properties=["lastplayed"],
                sort={"method": "lastplayed", "order": "descending"}, limits={"start": 0, "end": SHOW_LIMIT},
                filter={"field": "inprogress", "operator": "true", "value": ""}).get("tvshows", [])
    items = []
    for show in shows:
        episode = next_episode(show["tvshowid"])
        if episode:
            items.append((episode["file"], list_item(episode), False))
    xbmcplugin.addDirectoryItems(handle, items, len(items))
    xbmcplugin.setContent(handle, "episodes")


def main():
    handle = int(sys.argv[1])
    params = dict(parse_qsl(sys.argv[2].lstrip("?")))
    if params.get("info") == "nextup":
        nextup(handle)
    xbmcplugin.endOfDirectory(handle, cacheToDisc=False)


if __name__ == "__main__":
    main()
