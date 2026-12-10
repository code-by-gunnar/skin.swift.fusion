"""Search helper: RunScript(special://skin/scripts/search.py), run by the search field (9100 in
Custom_1121_Search.xml) whenever its text changes.

Sets the Home property fusion_search to the field's text as a JSON string, URL-encoded, ready to go
into the `value` of the xsp rule the result rails filter on (FusionSearch* in Includes_Fusion.xml).
Kodi's $ESCINFO quotes the text for JSON but leaves it raw in the URL, where '&' ends the xsp option
and '%' or '+' are decoded; so the encoding is done here. An empty field clears the property.
"""
import json
from urllib.parse import quote

import xbmc
import xbmcgui

FIELD = "Control.GetLabel(9100).index(1)"
HOME = xbmcgui.Window(10000)

while True:
    text = xbmc.getInfoLabel(FIELD)
    HOME.setProperty("fusion_search", quote(json.dumps(text, ensure_ascii=False), safe="") if text else "")
    if xbmc.getInfoLabel(FIELD) == text:  # typed on while this ran: go again, so the last text wins
        break
