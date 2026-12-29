#!/usr/bin/env python3
"""The update site Kodi reads (GitHub Pages, branch gh-pages), built into a folder from a release zip:

  index.html, repository.swiftfusion-<v>.zip     what a user downloads and installs once
  omega/addons.xml, addons.xml.sha256            the add-ons on offer and their versions
  omega/<id>/<id>-<v>.zip, .zip.sha256, artwork  each add-on, where Kodi's datadir expects it

  tools/make_repo.py SITE_DIR [--skin-zip ZIP] [--base-url URL]

--skin-zip defaults to dist/skin.swift.fusion-<addon.xml version>.zip (tools/build.sh). The listing is read
from inside the zip, so it always describes the file users get. --base-url points the repository add-on at
another server (trials against a local one).
"""
import argparse
import hashlib
import io
import re
import shutil
import xml.etree.ElementTree as ET
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SOURCE = ROOT / "tools" / "repository"
BASE_URL = "https://code-by-gunnar.github.io/skin.swift.fusion"
SKIN, REPO = "skin.swift.fusion", "repository.swiftfusion"


def repository_zip(base_url):
    """The repository add-on as zip bytes; fixed dates, so the same source gives the same file."""
    out = io.BytesIO()
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as z:
        for path in sorted(SOURCE.iterdir()):
            data = path.read_bytes()
            if path.name == "addon.xml":
                assert BASE_URL.encode() in data
                data = data.replace(BASE_URL.encode(), base_url.encode())
            z.writestr(zipfile.ZipInfo(f"{REPO}/{path.name}", (2026, 1, 1, 0, 0, 0)), data, zipfile.ZIP_DEFLATED)
    return out.getvalue()


def with_checksum(path, data):
    path.write_bytes(data)
    path.with_name(path.name + ".sha256").write_text(hashlib.sha256(data).hexdigest())


def publish(omega, addon_id, data):
    """Puts one add-on's zip and artwork in place; returns (version, its <addon> element)."""
    with zipfile.ZipFile(io.BytesIO(data)) as z:
        addon = ET.fromstring(z.read(f"{addon_id}/addon.xml"))
        assert addon.get("id") == addon_id, addon.get("id")
        folder = omega / addon_id
        folder.mkdir(parents=True)
        for asset in addon.find("extension[@point='xbmc.addon.metadata']/assets"):
            target = folder / asset.text
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(z.read(f"{addon_id}/{asset.text}"))
    version = addon.get("version")
    with_checksum(folder / f"{addon_id}-{version}.zip", data)
    return version, addon


def build(site, skin_zip, base_url=BASE_URL):
    omega = site / "omega"
    if omega.exists():
        shutil.rmtree(omega)  # generated: only the versions on offer stay
    for old in site.glob(f"{REPO}-*.zip"):
        old.unlink()
    repo_data = repository_zip(base_url)
    skin_version, skin = publish(omega, SKIN, skin_zip.read_bytes())
    repo_version, repo = publish(omega, REPO, repo_data)
    listing = ET.Element("addons")
    listing.extend([skin, repo])
    with_checksum(omega / "addons.xml", ET.tostring(listing, encoding="utf-8", xml_declaration=True))
    repo_name = f"{REPO}-{repo_version}.zip"
    (site / repo_name).write_bytes(repo_data)
    (site / ".nojekyll").touch()  # GitHub Pages: serve the files as they are
    # plain links: this page is also what Kodi's file manager lists when it is added as a source
    (site / "index.html").write_text(f"""<!DOCTYPE html>
<html lang="en">
<head><meta charset="utf-8"><meta name="viewport" content="width=device-width"><title>Swift Fusion repository</title></head>
<body>
<h1>Swift Fusion for Kodi 21 (Omega)</h1>
<p>Install this zip once in Kodi, then install the skin from it (Add-ons, Install from repository). Kodi brings in new versions by itself.</p>
<p><a href="{repo_name}">{repo_name}</a></p>
<p>Skin version {skin_version}.</p>
</body>
</html>
""")
    return skin_version, repo_version


def main():
    version = re.search(rf'<addon id="{SKIN}" version="([^"]+)"', (ROOT / "addon.xml").read_text()).group(1)
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("site", type=Path)
    ap.add_argument("--skin-zip", type=Path, default=ROOT / "dist" / f"{SKIN}-{version}.zip")
    ap.add_argument("--base-url", default=BASE_URL)
    args = ap.parse_args()
    args.site.mkdir(parents=True, exist_ok=True)
    skin, repo = build(args.site, args.skin_zip, args.base_url)
    print(f"{args.site}: {SKIN} {skin}, {REPO} {repo}")


if __name__ == "__main__":
    main()
