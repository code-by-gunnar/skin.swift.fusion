"""Info dialog helper: RunScript(special://skin/scripts/info.py,<action>,<dbtype>,<dbid>).

Kodi gives the Info dialog no resume time in minutes, no watched or favourite toggle and no
context menu, so this fills the gaps through JSON-RPC (never the database directly):

  load       window properties ResumeMinutes, MinutesLeft, Watched (1/0), Favourite (1/0), Tomatometer
             (Rotten Tomatoes critics %, when the item has one) and,
             for shows, seasons and episodes, ShowPath (the show's library folder: the seasons
             rail opens into it, the episodes rail lists from it). Run by the dialog's onload, and
             through load() by its hidden list (plugin.py ?info=infopage) when Information chosen
             inside the open dialog swaps the item without running onload again.
  watched    toggle watched (movie, episode, or every episode of a show / season)
  favourite  add to / remove from Kodi favourites
  menu       the on-screen "..." menu (a remote without a context-menu key reaches it)
  season N   close the dialog and open season N of the show (ShowPath) in the library; a dialog
             cannot do both itself, Kodi refuses to open a window under a modal dialog

Only library movies, shows, seasons and episodes are handled; anything else (sets, music videos,
files) is left alone, and so is an item whose lookup failed.
"""
import json
import sys
import time

import xbmc
import xbmcgui

DIALOG = 12003
WIN = xbmcgui.Window(DIALOG)
SUPPORTED = ("movie", "tvshow", "season", "episode")


class RpcError(Exception):
    pass


def rpc(method, **params):
    reply = json.loads(xbmc.executeJSONRPC(json.dumps(
        {"jsonrpc": "2.0", "id": 1, "method": method, "params": params})))
    if "error" in reply:
        xbmc.log(f"skin.swift.fusion info.py: {method} {params}: {reply['error']}", xbmc.LOGERROR)
        raise RpcError(method)
    return reply.get("result") or {}


def word(string_id):
    return xbmc.getLocalizedString(string_id)


def show_path(tvshowid):
    return f"videodb://tvshows/titles/{tvshowid}/"


class Item:
    """One library item as the database has it now. Raises RpcError (logged) if a lookup fails."""

    def __init__(self, dbtype, dbid):
        self.type, self.id = dbtype, int(dbid)
        self.resume = {"position": 0, "total": 0}
        self.runtime = 0
        self.show = None
        art = ["art"]
        if dbtype in ("movie", "episode"):
            props = ["playcount", "resume", "runtime", "file", "title"] + art
            if dbtype == "episode":
                props.append("tvshowid")
            details = self._details(f"VideoLibrary.Get{dbtype.title()}Details", f"{dbtype}details",
                                    **{f"{dbtype}id": self.id, "properties": props})
            self.watched = details.get("playcount", 0) > 0
            self.resume = details.get("resume", self.resume)
            self.runtime = details.get("runtime", 0)
            self.title, self.file = details.get("title", ""), details.get("file", "")
            self.show = details.get("tvshowid")
            self.art = details.get("art", {}).get("poster") or details.get("art", {}).get("thumb", "")
            return
        if dbtype == "season":
            details = self._details("VideoLibrary.GetSeasonDetails", "seasondetails", seasonid=self.id,
                                    properties=["tvshowid", "season", "showtitle", "episode", "watchedepisodes"] + art)
            self.show, self.season = details["tvshowid"], details["season"]
            self.path = f"{show_path(self.show)}{self.season}/"
            self.title = details.get("showtitle", "")
        else:
            details = self._details("VideoLibrary.GetTVShowDetails", "tvshowdetails", tvshowid=self.id,
                                    properties=["episode", "watchedepisodes", "title"] + art)
            self.show, self.season = self.id, None
            self.path = show_path(self.id)
            self.title = details.get("title", "")
        total = details.get("episode", 0)
        self.watched = total > 0 and details.get("watchedepisodes", 0) >= total
        self.art = details.get("art", {}).get("poster", "")

    @staticmethod
    def _details(method, key, **params):
        details = rpc(method, **params).get(key)
        if not details:
            xbmc.log(f"skin.swift.fusion info.py: {method} {params}: no {key}", xbmc.LOGERROR)
            raise RpcError(method)
        return details

    # --- favourites: media items by file, shows and seasons by their library folder
    def _favourite_args(self):
        if self.type in ("movie", "episode"):
            return {"title": self.title, "type": "media", "path": self.file, "thumbnail": self.art}
        return {"title": self.title, "type": "window", "window": "videos", "windowparameter": self.path,
                "thumbnail": self.art}

    def is_favourite(self):
        args = self._favourite_args()
        key = "path" if args["type"] == "media" else "windowparameter"
        favs = rpc("Favourites.GetFavourites", properties=["path", "windowparameter"]).get("favourites") or []
        return any(f.get(key) == args[key] for f in favs)

    def toggle_favourite(self):
        rpc("Favourites.AddFavourite", **self._favourite_args())  # Kodi adds, or removes if present

    # --- watched
    def set_watched(self, watched):
        state = {"playcount": 1 if watched else 0, "resume": {"position": 0, "total": 0}}
        if self.type in ("movie", "episode"):
            rpc(f"VideoLibrary.Set{self.type.title()}Details", **{f"{self.type}id": self.id}, **state)
            return
        params = {"tvshowid": self.show}
        if self.season is not None:
            params["season"] = self.season
        for ep in rpc("VideoLibrary.GetEpisodes", **params).get("episodes") or []:
            rpc("VideoLibrary.SetEpisodeDetails", episodeid=ep["episodeid"], **state)


# every property load() sets: all cleared first, so a new title never shows the previous one's state
PAGE_PROPERTIES = ("ResumeMinutes", "MinutesLeft", "ShowPath", "Tomatometer", "Favourite", "Watched",
                   "PlotExpanded")


def load(dbtype, dbid):
    """The page state for the dialog's item; nothing but cleared properties for anything unsupported."""
    for name in PAGE_PROPERTIES:
        WIN.clearProperty(name)
    if dbtype not in SUPPORTED or not dbid.isdigit():
        return
    try:
        publish(Item(dbtype, dbid))
    except RpcError:
        pass  # logged


def publish(item):
    position = item.resume.get("position", 0)
    total = item.resume.get("total", 0) or item.runtime
    if position > 0 and not item.watched:
        WIN.setProperty("ResumeMinutes", str(max(1, round(position / 60))))
        WIN.setProperty("MinutesLeft", str(max(1, round((total - position) / 60))))
    else:
        WIN.clearProperty("ResumeMinutes")
        WIN.clearProperty("MinutesLeft")
    if item.show is not None:
        WIN.setProperty("ShowPath", show_path(item.show))
    else:
        WIN.clearProperty("ShowPath")
    publish_tomatometer()
    WIN.setProperty("Favourite", "1" if item.is_favourite() else "0")
    WIN.setProperty("Watched", "1" if item.watched else "0")  # last: tests wait for it


def publish_tomatometer():
    """Rotten Tomatoes critics score as a percentage (Kodi keeps it on a 0-10 scale: 6.7 -> 67)."""
    score = xbmc.getInfoLabel("ListItem.Rating(tomatometerallcritics)")
    try:
        WIN.setProperty("Tomatometer", str(round(float(score) * 10)))
    except ValueError:
        WIN.clearProperty("Tomatometer")


def refresh_home_rails():
    """Embuary's rails reload when this property changes (its own refresh waits 10 s)."""
    xbmcgui.Window(10000).setProperty("EmbuaryWidgetUpdate", time.strftime("%Y%m%d%H%M%S") + str(time.time() % 1))


def toggle_watched(item):
    item.set_watched(not item.watched)
    publish(Item(item.type, item.id))
    refresh_home_rails()


def toggle_favourite(item):
    item.toggle_favourite()
    WIN.setProperty("Favourite", "1" if item.is_favourite() else "0")


def menu(item):
    cond = xbmc.getCondVisibility
    entries = []
    if item.type in ("movie", "episode") and WIN.getProperty("ResumeMinutes"):
        entries.append((word(12021), "SendClick(12003,8)"))
    entries.append((word(16104) if item.watched else word(16103), lambda: toggle_watched(item)))
    entries.append((word(14077) if item.is_favourite() else word(14076), lambda: toggle_favourite(item)))
    if cond("Control.IsEnabled(7)"):
        entries.append((word(38023), "SendClick(12003,7)"))
    if item.type == "movie":
        # Versions / Extras only when the movie has them; managing them stays in the library context menu
        if cond("ListItem.HasVideoVersions"):
            entries.append((word(40000), "SendClick(12003,14)"))
        if cond("ListItem.HasVideoExtras"):
            entries.append((word(40211), "SendClick(12003,15)"))
        set_id = xbmc.getInfoLabel("ListItem.SetID")
        if set_id:
            entries.append((word(20457), f"Dialog.Close(all,true)|ActivateWindow(Videos,videodb://movies/sets/{set_id}/?setid={set_id},return)"))
    if xbmc.getInfoLabel("ListItem.Director") and item.type in ("movie", "episode"):
        entries.append((word(20339), "SendClick(12003,13)"))
    if cond("Control.IsEnabled(10)"):
        entries.append((word(13511), "SendClick(12003,10)"))
    if cond("Control.IsEnabled(6)"):
        entries.append((word(184), "SendClick(12003,6)"))
    choice = xbmcgui.Dialog().contextmenu([label for label, _ in entries])
    if choice < 0:
        return
    action = entries[choice][1]
    if callable(action):
        action()
    else:
        for builtin in action.split("|"):
            xbmc.executebuiltin(builtin)


def open_season(season):
    path = WIN.getProperty("ShowPath")
    if not path:
        return
    xbmc.executebuiltin(f"Dialog.Close({DIALOG},true)")
    xbmc.executebuiltin(f"ActivateWindow(Videos,{path}{season}/,return)")


ACTIONS = {"watched": toggle_watched, "favourite": toggle_favourite, "menu": menu}


def main(argv):
    if len(argv) == 3 and argv[1] == "season" and argv[2].isdigit():
        open_season(argv[2])
        return
    if len(argv) == 4 and argv[1] == "load":
        load(argv[2], argv[3])
        return
    if len(argv) < 4 or argv[1] not in ACTIONS or argv[2] not in SUPPORTED or not argv[3].isdigit():
        return
    try:
        ACTIONS[argv[1]](Item(argv[2], argv[3]))
    except RpcError:
        pass  # logged; nothing toggled on a failed lookup


if __name__ == "__main__":
    main(sys.argv)
