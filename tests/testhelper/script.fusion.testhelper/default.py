import sys
import time
from urllib.parse import parse_qsl

import xbmc
import xbmcgui

# Kodi passes params as key=value argv entries (or one query string); handle both.
params = {}
for arg in sys.argv[1:]:
    params.update(parse_qsl(arg.lstrip("?")))

if "builtin" in params:
    xbmc.executebuiltin(params["builtin"])

kind = params.get("dialog")
if kind == "yesno":
    xbmcgui.Dialog().yesno("Fusion test", "Yes or no?")
elif kind == "ok":
    xbmcgui.Dialog().ok("Fusion test", "OK dialog")
elif kind == "progress":
    d = xbmcgui.DialogProgress()
    # lines=N: a message of N lines, as Trakt's sync shows (heading, title, count)
    d.create("Fusion test", "\n".join(f"Line {i + 1}: gypq" for i in range(int(params.get("lines", 0)))) or "Working...")
    d.update(40)
    for _ in range(100):  # stay open ~10s or until closed by the test
        if d.iscanceled():
            break
        xbmc.sleep(100)
    d.close()
elif kind == "progressbg":
    # background progress (DialogExtendedProgressBar), like a library scan
    d = xbmcgui.DialogProgressBG()
    d.create("Scanning movies using The Movie Database Python", "Breeder")
    d.update(42)
    for _ in range(100):  # stay open ~10s or until the test closes it
        if xbmcgui.Window(10000).getProperty("fusion_test_stop"):
            break
        xbmc.sleep(100)
    xbmcgui.Window(10000).clearProperty("fusion_test_stop")
    d.close()
elif kind == "select":
    xbmcgui.Dialog().select("Fusion test", ["First option", "Second option", "Third option"])
elif kind == "contextmenu":
    count = int(params.get("count", 0))  # count=N: a long menu of N numbered entries
    entries = [f"Entry {i + 1}" for i in range(count)] if count else ["Play", "Mark as watched", "Information", "Remove"]
    xbmcgui.Dialog().contextmenu(entries)
elif kind == "multiselect":
    xbmcgui.Dialog().multiselect("Fusion test", ["First option", "Second option", "Third option"], preselect=[1])
elif kind == "keyboard":
    xbmcgui.Dialog().input("Fusion test", "Kodi")
elif kind == "numeric":
    xbmcgui.Dialog().numeric(0, "Fusion test", "1234")
elif kind == "textviewer":
    xbmcgui.Dialog().textviewer("Fusion test", "Text viewer body.\n\n" + "A longer paragraph of text. " * 30)
