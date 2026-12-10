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
YES_BUTTON_ID = 11  # DialogConfirm yes button (no is 10)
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


def assert_focus_visible(where: str) -> int:
    """Something is focused, and it is visible and enabled; returns its id."""
    cid = int(info("System.CurrentControlId")["System.CurrentControlId"] or 0)
    assert cid != 0, f"{where}: nothing focused"
    if cid < 0:  # controls Kodi builds itself (settings rows, -200...) have negative ids no condition can query
        return cid
    assert cond(f"Control.IsVisible({cid}) + Control.IsEnabled({cid})"), f"{where}: focus on hidden/disabled {cid}"
    return cid


def wait_for(expr: str, timeout: float = 5) -> bool:
    end = time.time() + timeout
    while True:
        if cond(expr):
            return True
        if time.time() >= end:
            return False
        time.sleep(0.25)


def screenshot(name: str, use_builtin: bool = False) -> Path:
    """use_builtin: the screenshot *action* closes some dialogs (e.g. the shutdown menu) before it
    is taken; the TakeScreenshot builtin does not."""
    SHOTS.mkdir(exist_ok=True)
    if not _state["shots"]:
        rpc("Settings.SetSettingValue", {"setting": "debug.screenshotpath", "value": str(SHOTS) + "/"})
        _state["shots"] = True
    before = {p: p.stat().st_mtime for p in SHOTS.glob("screenshot*")}
    if use_builtin:
        builtin("TakeScreenshot")
    else:
        action("screenshot")
    end = time.time() + 5
    while time.time() < end:
        new = [p for p in SHOTS.glob("screenshot*") if before.get(p) != p.stat().st_mtime]
        new = [p for p in new if p.stat().st_size > 0]
        if new:
            src = max(new, key=lambda p: p.stat().st_mtime)
            size = src.stat().st_size
            time.sleep(0.3)
            if not src.exists() or src.stat().st_size != size:
                continue  # still being written
            dst = SHOTS / f"{name}.png"
            dst.parent.mkdir(exist_ok=True)
            src.replace(dst)
            return dst
        time.sleep(0.2)
    raise TimeoutError("Kodi did not write a screenshot")


_WARN_WORDS = ("skin", "include", "texture", "font", "variable")
# Known noise seen in kodi.log, unrelated to the skin: the NAS being unreachable
# (SMB/TRUENAS lookups, permission errors) and Kodi's own cache/seek warnings.
_IGNORE = ("TRUENAS", "SMBFile", "unix_err", "CFileCache",
           # Kodi-internal: CGUIDialogContextMenu::OnDeinitWindow (Kodi 21 GUIDialogContextMenu.cpp)
           # deletes its cloned buttons before CGUIDialog::OnDeinitWindow frees resources, and no
           # destructor releases textures, so after any context menu the next skin unload warns about
           # the template's focus texture (reproduced: only a context menu visit leaves the warning;
           # settings windows and every other dialog do not; swapping the template texture moves it).
           # The template has a file of its own so only this one warning is ignored.
           "Having to cleanup texture fusion/menu_focus.png")


def log_mark() -> int:
    return LOG.stat().st_size if LOG.exists() else 0


def _log_since(mark: int) -> list[str]:
    with LOG.open("rb") as f:
        f.seek(mark)
        return f.read().decode("utf-8", "replace").splitlines()


def wait_for_log(mark: int, text: str, timeout: float = 15) -> bool:
    end = time.time() + timeout
    while time.time() < end:
        if any(text in ln for ln in _log_since(mark)):
            return True
        time.sleep(0.2)
    return False


def log_errors_since(mark: int) -> list[str]:
    """Every error line, plus warnings that mention skin/include/texture/font/variable."""
    out = []
    for ln in _log_since(mark):
        if any(i in ln for i in _IGNORE):
            continue
        low = ln.lower()
        if " error <" in low or (" warning <" in low and any(w in low for w in _WARN_WORDS)):
            out.append(ln)
    return out


def reload_skin(timeout: float = 20):
    """ReloadSkin() and block until Kodi logs that the skin finished loading."""
    mark = log_mark()
    builtin("ReloadSkin()")
    assert wait_for_log(mark, "skin loaded...", timeout), "skin did not reload"


def _skin() -> str:
    return rpc("Settings.GetSettingValue", {"setting": "lookandfeel.skin"})["value"]


def use_skin(addon_id: str):
    if _skin() != addon_id:
        rpc("Addons.SetAddonEnabled", {"addonid": addon_id, "enabled": True})
        rpc("Settings.SetSettingValue", {"setting": "lookandfeel.skin", "value": addon_id})
        end = time.time() + 45
        while time.time() < end:  # skin load blocks the UI; the keep-skin dialog defaults to "No"
            if cond("Window.IsActive(yesnodialog)"):
                builtin(f"SetFocus({YES_BUTTON_ID})")  # dialog focuses "No" by default
                time.sleep(0.3)
                press("Select")
                break
            time.sleep(0.3)
    end = time.time() + 20
    while _skin() != addon_id and time.time() < end:
        time.sleep(0.3)
    assert _skin() == addon_id, f"{addon_id} not active"
    assert wait_for("Window.IsActive(home)", 20), "Home not active"
    assert cond(f"System.AddonIsEnabled({addon_id})")
