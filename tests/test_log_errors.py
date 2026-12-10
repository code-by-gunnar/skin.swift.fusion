import sys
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
    failed = False
    try:
        PROBE.write_text(BROKEN)
        kodi.reload_skin()
        mark = kodi.log_mark()
        kodi.builtin("ActivateWindow(1199)")
        assert kodi.wait_for("Window.IsActive(1199)", 5)
        errs = kodi.log_errors_since(mark)
        assert any("NoSuchIncludeFusionProbe" in e for e in errs), errs
    except BaseException:
        failed = True
        raise
    finally:
        PROBE.unlink(missing_ok=True)
        try:
            if kodi.cond("Window.IsActive(1199)"):
                kodi.action("back")
            kodi.reload_skin()  # drop the probe from the loaded skin
        except Exception:
            if not failed:  # never mask the original assertion
                raise
    assert not PROBE.exists()
