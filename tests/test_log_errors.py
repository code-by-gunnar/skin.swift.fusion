from pathlib import Path

PROBE = Path(__file__).resolve().parent.parent / "xml" / "Custom_1199_LogProbe.xml"
BROKEN = """<?xml version="1.0" encoding="UTF-8"?>
<window type="window" id="1199">
	<controls>
		<include>NoSuchIncludeFusionProbe</include>
		<control type="image">
			<texture>no_such_texture_fusion_probe.png</texture>
		</control>
		<control type="label">
			<font>no_such_font_fusion_probe</font>
			<label>probe</label>
		</control>
	</controls>
</window>
"""


def test_log_errors_since_catches_broken_skin(kodi):
    try:
        PROBE.write_text(BROKEN)
        kodi.reload_skin()
        mark = kodi.log_mark()
        kodi.builtin("ActivateWindow(1199)")
        assert kodi.wait_for("Window.IsActive(1199)", 5)
        errs = kodi.log_errors_since(mark)
        assert errs, "broken probe window produced no flagged log lines"
    finally:
        kodi.action("back")
        PROBE.unlink(missing_ok=True)
        kodi.reload_skin()
    assert not PROBE.exists()
