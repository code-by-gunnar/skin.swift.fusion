"""The skin's own list source: plugin://skin.swift.fusion/?info=<name> (addon.xml, xbmc.python.pluginsource).

  nextup      one episode per show being watched, most recently played show first: the episode after the
              last one played. A show whose last played episode is still in progress is left out: that
              episode is already in Continue watching, so listing it here would show it twice.
  favourites  Kodi's favourites of one kind (&kind=movie|tvshow|episode|other), in the user's order. A
              favourite that is a library movie, show or episode is listed as that item (its art, watched
              state, info page); anything else (add-ons, folders, windows) as itself, run on Select
              through ?action=favourite&n=<index>.

  infopage    no items: loads the Info dialog's page state for &dbtype=&dbid= (info.load). The dialog's
              hidden list asks for it, so it runs again whenever the dialog's item changes.

RunScript(special://skin/scripts/plugin.py,count_favourites) sets Home's window properties
fusion_fav_<kind> to each kind's count, so the Favourites screen shows only the rows that have items.

Read through JSON-RPC only, never the database directly.
"""
import json
import os
import sys
import time
from urllib.parse import parse_qsl

import xbmc
import xbmcgui
import xbmcplugin

SHOW_LIMIT = 25
EPISODE_PROPS = ["title", "plot", "season", "episode", "showtitle", "tvshowid", "file", "art", "runtime",
                 "rating", "firstaired", "playcount", "resume", "lastplayed", "streamdetails"]
MOVIE_PROPS = ["title", "plot", "year", "file", "art", "runtime", "rating", "mpaa", "playcount", "resume",
               "lastplayed", "streamdetails", "genre"]
SHOW_PROPS = ["title", "plot", "year", "file", "art", "rating", "mpaa", "playcount", "episode",
              "watchedepisodes", "season", "genre"]
KINDS = ("movie", "tvshow", "episode", "other")
FAVOURITE_PROPS = ["path", "thumbnail", "window", "windowparameter"]
FAVOURITES_WINDOW = 1122  # xml/Custom_1122_Favourites.xml
FAVOURITE_ROWS = (7100, 7200, 7300, 7400)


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


def add_streams(tag, details):
    for stream in details.get("streamdetails", {}).get("video", [])[:1]:
        tag.addVideoStream(xbmc.VideoStreamDetail(width=stream["width"], height=stream["height"],
                                                  codec=stream["codec"], duration=stream["duration"],
                                                  hdrtype=stream.get("hdrtype", "")))
    for stream in details.get("streamdetails", {}).get("audio", [])[:1]:
        tag.addAudioStream(xbmc.AudioStreamDetail(channels=stream["channels"], codec=stream["codec"],
                                                  language=stream["language"]))


def library_item(kind, details):
    """A list item for a library movie, show or episode, as the library itself would give it."""
    item = xbmcgui.ListItem(details["title"], offscreen=True)
    tag = item.getVideoInfoTag()
    tag.setDbId(details[f"{kind}id"])
    tag.setMediaType(kind)
    tag.setTitle(details["title"])
    tag.setPlot(details["plot"])
    tag.setRating(details["rating"])
    tag.setPlaycount(details["playcount"])
    if kind == "episode":
        tag.setTvShowTitle(details["showtitle"])
        tag.setSeason(details["season"])
        tag.setEpisode(details["episode"])
        tag.setFirstAired(details["firstaired"])
        item.setProperty("TvShowDBID", str(details["tvshowid"]))
    else:
        tag.setYear(details["year"])
        tag.setMpaa(details["mpaa"])
        tag.setGenres(details["genre"])
    if kind == "tvshow":  # the counts the watched marks read
        total, watched = details["episode"], details["watchedepisodes"]
        item.setProperty("TotalEpisodes", str(total))
        item.setProperty("WatchedEpisodes", str(watched))
        item.setProperty("UnWatchedEpisodes", str(total - watched))
        item.setProperty("TotalSeasons", str(details["season"]))
    else:
        tag.setDuration(details["runtime"])
        tag.setLastPlayed(details["lastplayed"])
        tag.setPath(details["file"])
        tag.setResumePoint(details["resume"]["position"], details["resume"]["total"])
        add_streams(tag, details)
    item.setArt(details["art"])
    return item


def nextup(handle):
    shows = rpc("VideoLibrary.GetTVShows", properties=["lastplayed"],
                sort={"method": "lastplayed", "order": "descending"}, limits={"start": 0, "end": SHOW_LIMIT},
                filter={"field": "inprogress", "operator": "true", "value": ""}).get("tvshows", [])
    items = []
    for show in shows:
        episode = next_episode(show["tvshowid"])
        if episode:
            items.append((episode["file"], library_item("episode", episode), False))
    xbmcplugin.addDirectoryItems(handle, items, len(items))
    xbmcplugin.setContent(handle, "episodes")


def library_match(favourite):
    """(kind, details) of the library item a favourite points at, or ("other", None)."""
    path = favourite.get("path") or ""
    if favourite["type"] == "media" and path:
        folder, name = os.path.split(path)
        where = {"and": [{"field": "filename", "operator": "is", "value": name},
                         {"field": "path", "operator": "is", "value": folder + "/"}]}
        for kind, method, props in (("movie", "VideoLibrary.GetMovies", MOVIE_PROPS),
                                    ("episode", "VideoLibrary.GetEpisodes", EPISODE_PROPS)):
            found = rpc(method, properties=props, filter=where, limits={"start": 0, "end": 1}).get(f"{kind}s")
            if found:
                return kind, found[0]
    folder = favourite.get("windowparameter") or ""
    show = folder.removeprefix("videodb://tvshows/titles/").strip("/")
    if favourite["type"] == "window" and folder.startswith("videodb://tvshows/titles/") and show.isdigit():
        details = rpc("VideoLibrary.GetTVShowDetails", tvshowid=int(show), properties=SHOW_PROPS)
        if details.get("tvshowdetails"):
            return "tvshow", details["tvshowdetails"]
    return "other", None


def favourites():
    return rpc("Favourites.GetFavourites", properties=FAVOURITE_PROPS).get("favourites") or []


def favourite_command(favourite):
    """The builtin that runs a favourite, as Kodi's own favourites list would."""
    kind, path = favourite["type"], favourite.get("path") or ""
    if kind == "window":
        return f'ActivateWindow({favourite["window"]},"{favourite.get("windowparameter") or ""}",return)'
    if kind == "media":
        return f'PlayMedia("{path}")'
    if kind == "script":
        return f'RunScript("{path}")'
    if kind == "androidapp":
        return f'StartAndroidActivity("{path}")'
    return ""


def favourites_of(handle, kind, base):
    items = []
    for index, favourite in enumerate(favourites()):
        found, details = library_match(favourite)
        if found != kind:
            continue
        if details:
            folder = found == "tvshow"
            url = f'videodb://tvshows/titles/{details["tvshowid"]}/' if folder else details["file"]
            items.append((url, library_item(found, details), folder))
        else:
            item = xbmcgui.ListItem(favourite["title"], offscreen=True)
            item.setArt({"thumb": favourite.get("thumbnail") or "", "icon": favourite.get("thumbnail") or ""})
            items.append((f"{base}?action=favourite&n={index}", item, False))
    xbmcplugin.addDirectoryItems(handle, items, len(items))
    xbmcplugin.setContent(handle, {"movie": "movies", "tvshow": "tvshows", "episode": "episodes"}.get(kind, ""))


def count_favourites():
    counts = dict.fromkeys(KINDS, 0)
    for favourite in favourites():
        counts[library_match(favourite)[0]] += 1
    home = xbmcgui.Window(10000)
    for kind, count in counts.items():
        home.setProperty(f"fusion_fav_{kind}", str(count))
    home.setProperty("fusion_fav_reload", str(time.time()))  # new list URLs: the rows reload
    focus_first_row()


def focus_first_row():
    """The Favourites screen opens before its rows have loaded, so its default focus (the rows) finds
    nothing to take it; give it to the rows once the first one has items."""
    loaded = " | ".join(f"Integer.IsGreater(Container({row}).NumItems,0)" for row in FAVOURITE_ROWS)
    monitor = xbmc.Monitor()
    for _ in range(100):  # up to 10 s: the first listing after Kodi starts is slow
        if not xbmc.getCondVisibility(f"Window.IsActive({FAVOURITES_WINDOW})"):
            return
        if xbmc.getCondVisibility(loaded):
            if not xbmc.getCondVisibility("ControlGroup(9000).HasFocus"):
                xbmc.executebuiltin("SetFocus(7000)")
            return
        if monitor.waitForAbort(0.1):
            return


def main():
    if len(sys.argv) > 1 and sys.argv[1] == "count_favourites":
        count_favourites()
        return
    base, handle = sys.argv[0], int(sys.argv[1])
    params = dict(parse_qsl(sys.argv[2].lstrip("?")))
    if params.get("action") == "favourite":
        listed = favourites()
        index = int(params.get("n", -1))
        if 0 <= index < len(listed) and favourite_command(listed[index]):
            xbmc.executebuiltin(favourite_command(listed[index]))
        return
    if params.get("info") == "infopage":
        import info  # scripts/info.py, beside this file
        info.load(params.get("dbtype", ""), params.get("dbid", ""))
    elif params.get("info") == "nextup":
        nextup(handle)
    elif params.get("info") == "favourites" and params.get("kind") in KINDS:
        favourites_of(handle, params["kind"], base)
    xbmcplugin.endOfDirectory(handle, cacheToDisc=False)


if __name__ == "__main__":
    main()
