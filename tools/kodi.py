"""JSON-RPC harness for driving the live Kodi on this Mac (raw TCP, port 9090)."""
import json
import socket
import time
from pathlib import Path

HOST, PORT = "localhost", 9090
ROOT = Path(__file__).resolve().parent.parent
SHOTS = ROOT / "screenshots"
LOG = Path.home() / "Library/Logs/kodi.log"
HELPER = "script.fusion.testhelper"
KEYS = {"Up", "Down", "Left", "Right", "Select", "Back", "ContextMenu", "Info"}
_state = {"id": 0, "shots": False}


def rpc(method: str, params: dict | None = None, timeout: float = 15) -> dict:
    _state["id"] += 1
    rid = _state["id"]
    msg = {"jsonrpc": "2.0", "method": method, "id": rid}
    if params is not None:
        msg["params"] = params
    dec, buf = json.JSONDecoder(), ""
    with socket.create_connection((HOST, PORT), timeout=timeout) as s:
        s.sendall(json.dumps(msg).encode())
        while True:
            data = s.recv(65536)
            if not data:
                raise ConnectionError("Kodi closed the socket")
            buf += data.decode("utf-8", "replace")
            while buf.strip():
                try:
                    obj, end = dec.raw_decode(buf.lstrip())
                except json.JSONDecodeError:
                    break  # incomplete, read more
                buf = buf.lstrip()[end:]
                if obj.get("id") == rid:
                    if "error" in obj:
                        raise RuntimeError(f"{method}: {obj['error']}")
                    return obj.get("result")


def info(*labels: str) -> dict[str, str]:
    return rpc("XBMC.GetInfoLabels", {"labels": list(labels)})


def cond(expr: str) -> bool:
    return bool(rpc("XBMC.GetInfoBooleans", {"booleans": [expr]})[expr])


def builtin(cmd: str):
    rpc("Addons.ExecuteAddon", {"addonid": HELPER, "params": {"builtin": cmd}})


def action(name: str):
    rpc("Input.ExecuteAction", {"action": name})


def window() -> int:
    return rpc("GUI.GetProperties", {"properties": ["currentwindow"]})["currentwindow"]["id"]


def focused() -> tuple[int, str]:
    ctl = rpc("GUI.GetProperties", {"properties": ["currentcontrol"]})["currentcontrol"]["label"]
    return int(info("System.CurrentControlId")["System.CurrentControlId"] or 0), ctl


def press(*keys: str, wait: float = 0.4):
    for k in keys:
        if k not in KEYS:
            raise ValueError(f"unknown key {k}")
        rpc(f"Input.{k}")
        time.sleep(wait)


def wait_for(expr: str, timeout: float = 5) -> bool:
    end = time.time() + timeout
    while True:
        if cond(expr):
            return True
        if time.time() >= end:
            return False
        time.sleep(0.25)


def screenshot(name: str) -> Path:
    SHOTS.mkdir(exist_ok=True)
    if not _state["shots"]:
        rpc("Settings.SetSettingValue", {"setting": "debug.screenshotpath", "value": str(SHOTS) + "/"})
        _state["shots"] = True
    before = {p: p.stat().st_mtime for p in SHOTS.glob("screenshot*")}
    action("screenshot")
    end = time.time() + 5
    while time.time() < end:
        new = [p for p in SHOTS.glob("screenshot*") if before.get(p) != p.stat().st_mtime]
        if new:
            time.sleep(0.3)
            src = max(new, key=lambda p: p.stat().st_mtime)
            dst = SHOTS / f"{name}.png"
            src.replace(dst)
            return dst
        time.sleep(0.2)
    raise TimeoutError("Kodi did not write a screenshot")


_ERR_WORDS = ("skin", "xml", "include", "texture", "control")


def log_mark() -> int:
    return LOG.stat().st_size if LOG.exists() else 0


def log_errors_since(mark: int) -> list[str]:
    with LOG.open("rb") as f:
        f.seek(mark)
        text = f.read().decode("utf-8", "replace")
    return [
        ln for ln in text.splitlines()
        if "ERROR" in ln and any(w in ln.lower() for w in _ERR_WORDS)
    ]


def _skin() -> str:
    return rpc("Settings.GetSettingValue", {"setting": "lookandfeel.skin"})["value"]


def use_skin(addon_id: str):
    if _skin() != addon_id:
        rpc("Addons.SetAddonEnabled", {"addonid": addon_id, "enabled": True})
        rpc("Settings.SetSettingValue", {"setting": "lookandfeel.skin", "value": addon_id})
        end = time.time() + 45
        while time.time() < end:  # skin load blocks the UI; the keep-skin dialog defaults to "No"
            if cond("Window.IsActive(yesnodialog)"):
                if info("System.CurrentControl")["System.CurrentControl"] != "Yes":
                    press("Left", wait=0.3)
                press("Select")
                break
            time.sleep(0.3)
    end = time.time() + 20
    while _skin() != addon_id and time.time() < end:
        time.sleep(0.3)
    assert _skin() == addon_id, f"{addon_id} not active"
    assert wait_for("Window.IsActive(home)", 20), "Home not active"
    assert cond(f"System.AddonIsEnabled({addon_id})")
