"""tools/build.sh: the installable zip for the Shield (Kodi > Add-ons > Install from zip file)."""
import re
import subprocess
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def test_build_zip():
    out = subprocess.run([str(ROOT / "tools" / "build.sh")], cwd=ROOT, capture_output=True, text=True, check=True)
    version = re.search(r'<addon id="skin.swift.fusion" version="([^"]+)"', (ROOT / "addon.xml").read_text()).group(1)
    path = ROOT / "dist" / f"skin.swift.fusion-{version}.zip"
    assert out.stdout.strip().endswith(str(path.relative_to(ROOT))), out.stdout
    names = zipfile.ZipFile(path).namelist()
    assert all(n.startswith("skin.swift.fusion/") for n in names)  # one folder, as Kodi expects
    inside = {n.removeprefix("skin.swift.fusion/") for n in names}
    for needed in ("addon.xml", "scripts/info.py", "scripts/search.py", "scripts/plugin.py", "fonts/OFL.txt",
                   "xml/Home.xml", "media/Textures.xbt", "resources/icon.png", "LICENSE.txt",
                   "LICENSE-lucide.txt"):
        assert needed in inside, needed
    # media/ is packed: Kodi unloads the skin in use while an update writes its files (a long grey screen on
    # the Shield with ~800 loose images)
    assert [n for n in inside if n.startswith("media/") and n != "media/"] == ["media/Textures.xbt"]
    assert len([n for n in names if not n.endswith("/")]) < 400
    for excluded in ("tests/", "tools/", "docs/", "screenshots/", ".superpowers/", "dist/", "requirements-dev.txt",
                     "xml/Custom_1199_LogProbe.xml", ".gitignore"):
        assert not any(n == excluded or n.startswith(excluded) for n in inside), excluded
