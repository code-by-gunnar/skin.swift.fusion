def test_skin_loads(kodi):
    assert kodi.rpc("Settings.GetSettingValue", {"setting": "lookandfeel.skin"})["value"] == "skin.swift.fusion"
    mark = kodi.log_mark()
    kodi.builtin("ReloadSkin()")
    assert kodi.wait_for("Window.IsActive(home)", 10)
    assert kodi.log_errors_since(mark) == []
    assert kodi.window() == 10000
    kodi.screenshot("00-estuary-fork-home")
