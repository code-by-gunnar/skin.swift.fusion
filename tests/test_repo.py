"""tools/make_repo.py: the update site Kodi reads for automatic updates."""
import hashlib
import sys
import xml.etree.ElementTree as ET
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))

import make_repo


def _skin_zip(path, version):
    with zipfile.ZipFile(path, "w") as z:
        z.writestr("skin.swift.fusion/addon.xml",
                   f'<addon id="skin.swift.fusion" version="{version}"><extension point="xbmc.addon.metadata">'
                   "<assets><icon>resources/icon.png</icon></assets></extension></addon>")
        z.writestr("skin.swift.fusion/resources/icon.png", b"icon")
    return path


def test_site_holds_what_kodi_asks_for(tmp_path):
    site = tmp_path / "site"
    site.mkdir()
    make_repo.build(site, _skin_zip(tmp_path / "old.zip", "1.0.0"))
    make_repo.build(site, _skin_zip(tmp_path / "new.zip", "1.0.1"))  # a release replaces the last one
    omega = site / "omega"
    listed = {a.get("id"): a.get("version") for a in ET.parse(omega / "addons.xml").getroot()}
    assert listed["skin.swift.fusion"] == "1.0.1" and set(listed) == {"skin.swift.fusion", "repository.swiftfusion"}
    # Kodi builds these paths itself: <datadir>/<id>/<id>-<version>.zip and .sha256 beside it
    files = [omega / "addons.xml"] + [omega / i / f"{i}-{v}.zip" for i, v in listed.items()]
    for path in files:
        assert Path(f"{path}.sha256").read_text() == hashlib.sha256(path.read_bytes()).hexdigest(), path
    assert (omega / "skin.swift.fusion" / "resources" / "icon.png").read_bytes() == b"icon"
    assert not (omega / "skin.swift.fusion" / "skin.swift.fusion-1.0.0.zip").exists()
    repo_zip = site / f"repository.swiftfusion-{listed['repository.swiftfusion']}.zip"
    assert f'href="{repo_zip.name}"' in (site / "index.html").read_text()
    text = zipfile.ZipFile(repo_zip).read("repository.swiftfusion/addon.xml").decode()
    assert text.count(f"{make_repo.BASE_URL}/omega") == 4
