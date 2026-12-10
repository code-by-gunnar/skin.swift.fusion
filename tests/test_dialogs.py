import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "tools"))

import pytest

import lint

ROOT = Path(__file__).resolve().parent.parent
BESPOKE = {
    "DialogContextMenu.xml",
    "DialogSelect.xml",
    "DialogConfirm.xml",
    "DialogNotification.xml",
    "DialogBusy.xml",
}

# name, window condition, how to open, control that must hold focus (None = no focus, e.g. toast)
DIALOGS = [
    ("contextmenu", "Window.IsActive(contextmenu)", ("dialog", "contextmenu"), 1000),
    ("select", "Window.IsActive(selectdialog)", ("dialog", "select"), 3),
    ("multiselect", "Window.IsActive(selectdialog)", ("dialog", "multiselect"), 3),
    ("yesno", "Window.IsActive(yesnodialog)", ("dialog", "yesno"), None),
    ("ok", "Window.IsActive(okdialog)", ("dialog", "ok"), None),
    ("progress", "Window.IsActive(progressdialog)", ("dialog", "progress"), None),
    ("notification", "Window.IsActive(notification)", ("builtin", "Notification(Fusion test,Notification body text,4000)"), None),
    ("busy", "Window.IsActive(busydialognocancel)", ("builtin", "ActivateWindow(busydialognocancel)"), None),
]


def test_bespoke_dialogs_pass_strict_lint():
    listed = {l.strip() for l in (ROOT / "tools" / "bespoke.txt").read_text().splitlines()}
    assert BESPOKE <= listed
    assert [f for f in lint.run(ROOT, listed, strict_only=True)] == []


def test_includes_fusion_registered():
    assert 'file="Includes_Fusion.xml"' in (ROOT / "xml" / "Includes.xml").read_text()
    text = (ROOT / "xml" / "Includes_Fusion.xml").read_text()
    for name in ("DialogPanel", "DialogRow", "PrimaryButton", "SecondaryButton"):
        assert f'<include name="{name}"' in text


def _open(kodi, how):
    kind, value = how
    if kind == "dialog":
        kodi.rpc("Addons.ExecuteAddon", {"addonid": kodi.HELPER, "params": {"dialog": value}})
    else:
        kodi.builtin(value)


@pytest.mark.parametrize("name,active,how,focus_id", DIALOGS, ids=[d[0] for d in DIALOGS])
def test_dialog_opens_renders_and_closes(kodi, name, active, how, focus_id):
    mark = kodi.log_mark()
    _open(kodi, how)
    assert kodi.wait_for(active, 8), f"{name} did not open"
    import time

    time.sleep(0.8)  # let the open animation finish
    if focus_id is not None:
        # context menu buttons are cloned from template 1000 into list 996, so accept the 996 group itself
        assert kodi.cond(f"ControlGroup(996).HasFocus") if name == "contextmenu" else kodi.cond(f"Control.HasFocus({focus_id})")
    kodi.screenshot(f"05-dialog-{name}")
    if name == "yesno":
        assert kodi.cond("Control.IsVisible(10)") and kodi.cond("Control.IsVisible(11)")
    if name == "progress":
        assert kodi.cond("Control.IsVisible(20)")
    if name in ("notification", "busy"):
        kodi.builtin("Dialog.Close(all,true)")
    else:
        kodi.press("Back")
    assert kodi.wait_for(f"!{active}", 6), f"{name} did not close"
    assert kodi.log_errors_since(mark) == []


def test_context_menu_from_home_widget_stays_on_screen(kodi):
    mark = kodi.log_mark()
    kodi.builtin("ActivateWindow(home)")
    assert kodi.wait_for("Window.IsActive(home)", 5)
    kodi.builtin("SetFocus(5300)")  # Recently added movies widget
    if not kodi.wait_for("Control.HasFocus(5300)", 3):
        pytest.skip("no widget with items on Home")
    kodi.press("ContextMenu")
    assert kodi.wait_for("Window.IsActive(contextmenu)", 5)
    import time

    time.sleep(0.8)
    kodi.screenshot("05-contextmenu-home-widget")
    kodi.press("Back")
    assert kodi.wait_for("!Window.IsActive(contextmenu)", 5)
    assert kodi.log_errors_since(mark) == []
