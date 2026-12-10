"""Info dialog helper: RunScript(special://skin/scripts/info.py,<action>,<dbtype>,<dbid>).

Kodi gives the Info dialog no resume time in minutes, no watched or favourite toggle and no
context menu, so this fills the gaps through JSON-RPC (never the database directly):

  load       window properties ResumeMinutes, MinutesLeft, Watched (1/0), Favourite (1/0) and, for
             a show, ShowPath (its library folder, which the seasons rail opens into)
  watched    toggle watched (movie, episode, or every episode of a show / season)
  favourite  add to / remove from Kodi favourites
  menu       the on-screen "..." menu (a remote without a context-menu key reaches it)
  season N   close the dialog and open season N of the show (ShowPath) in the library; a dialog
             cannot do both itself, Kodi refuses to open a window under a modal dialog
"""
import json
import sys
import time

import xbmc
import xbmcgui

DIALOG = 12003
WIN = xbmcgui.Window(DIALOG)
SCRIPT = "special://skin/scripts/info.py"


def rpc(method, **params):
    reply = json.loads(xbmc.executeJSONRPC(json.dumps(
        {"jsonrpc": "2.0", "id": 1, "method": method, "params": params})))
    return reply.get("result") or {}


def word(string_id):
    return xbmc.getLocalizedString(string_id)


class Item:
    def __init__(self, dbtype, dbid):
        self.type, self.id = dbtype, int(dbid)
        self.resume = {"position": 0, "total": 0}
        self.runtime = 0
        if dbtype in ("movie", "episode"):
            details = rpc(f"VideoLibrary.Get{dbtype.title()}Details", **{
                f"{dbtype}id": self.id, "properties": ["playcount", "resume", "runtime", "file", "title", "art"]})
            details = details.get(f"{dbtype}details", {})
            self.watched = details.get("playcount", 0) > 0
            self.resume = details.get("resume", self.resume)
            self.runtime = details.get("runtime", 0)
            self.title, self.file = details.get("title", ""), details.get("file", "")
            self.art = details.get("art", {}).get("poster") or details.get("art", {}).get("thumb", "")
        else:
            if dbtype == "season":
                details = rpc("VideoLibrary.GetSeasonDetails", seasonid=self.id,
                              properties=["tvshowid", "season", "showtitle", "episode", "watchedepisodes", "art"])
                details = details.get("seasondetails", {})
                self.show, self.season = details.get("tvshowid"), details.get("season")
                self.path = f"videodb://tvshows/titles/{self.show}/{self.season}/"
                self.title = details.get("showtitle", "")
            else:
                details = rpc("VideoLibrary.GetTVShowDetails", tvshowid=self.id,
                              properties=["episode", "watchedepisodes", "title", "art"])
                details = details.get("tvshowdetails", {})
                self.show, self.season = self.id, None
                self.path = f"videodb://tvshows/titles/{self.id}/"
                self.title = details.get("title", "")
            total = details.get("episode", 0)
            self.watched = total > 0 and details.get("watchedepisodes", 0) >= total
            self.art = details.get("art", {}).get("poster", "")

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


def publish(item):
    position = item.resume.get("position", 0)
    total = item.resume.get("total", 0) or item.runtime
    if position > 0 and not item.watched:
        WIN.setProperty("ResumeMinutes", str(max(1, round(position / 60))))
        WIN.setProperty("MinutesLeft", str(max(1, round((total - position) / 60))))
    else:
        WIN.clearProperty("ResumeMinutes")
        WIN.clearProperty("MinutesLeft")
    if item.type == "tvshow":
        WIN.setProperty("ShowPath", item.path)
    else:
        WIN.clearProperty("ShowPath")
    WIN.setProperty("Watched", "1" if item.watched else "0")
    WIN.setProperty("Favourite", "1" if item.is_favourite() else "0")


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
        entries.append((word(40000), "SendClick(12003,14)"))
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


def main(argv):
    if len(argv) == 3 and argv[1] == "season" and argv[2].isdigit():
        open_season(argv[2])
        return
    if len(argv) < 4 or not argv[3].isdigit():
        return
    item = Item(argv[2], argv[3])
    {"load": publish, "watched": toggle_watched, "favourite": toggle_favourite, "menu": menu}[argv[1]](item)


if __name__ == "__main__":
    main(sys.argv)
