#!/usr/bin/env python3
"""Baut das Kodi-Repository nach dist/.

Die Add-on-ZIPs werden aus den neuesten GitHub-Releases der in addons.json
gelisteten Projekte geladen. repository.stemaj wird aus dem Quellordner gepackt.
"""
import hashlib
import io
import json
import os
import shutil
import urllib.request
import xml.etree.ElementTree as ET
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DIST = ROOT / "dist"
REPO_ADDON = "repository.stemaj"


def http_get(url, accept=None):
    headers = {"User-Agent": "stemaj-kodi-repo"}
    if accept:
        headers["Accept"] = accept
    token = os.environ.get("GITHUB_TOKEN")
    if token:
        headers["Authorization"] = f"Bearer {token}"
    with urllib.request.urlopen(urllib.request.Request(url, headers=headers)) as r:
        return r.read()


def fetch_release_zip(github, addon_id):
    api = f"https://api.github.com/repos/{github}/releases/latest"
    release = json.loads(http_get(api, "application/vnd.github+json"))
    for asset in release["assets"]:
        if asset["name"].startswith(addon_id + "-") and asset["name"].endswith(".zip"):
            return http_get(asset["browser_download_url"])
    raise SystemExit(f"{github}: kein ZIP-Asset im Release {release['tag_name']}")


def pack_dir(src, addon_id):
    """Packt einen Add-on-Ordner als ZIP mit Top-Level-Ordner <addon_id>."""
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as z:
        for path in sorted(src.rglob("*")):
            if path.is_file():
                z.write(path, f"{addon_id}/{path.relative_to(src).as_posix()}")
    return buf.getvalue()


def write_addon(zip_bytes, addon_id, out):
    """Prüft das ZIP, schreibt es samt icon/fanart nach out/<id>/ und liefert addon.xml."""
    with zipfile.ZipFile(io.BytesIO(zip_bytes)) as z:
        names = set(z.namelist())
        if f"{addon_id}/addon.xml" not in names:
            raise SystemExit(f"{addon_id}: {addon_id}/addon.xml fehlt im ZIP")
        root = ET.fromstring(z.read(f"{addon_id}/addon.xml"))
        if root.get("id") != addon_id:
            raise SystemExit(f"{addon_id}: addon.xml hat id={root.get('id')}")
        target = out / addon_id
        target.mkdir(parents=True, exist_ok=True)
        (target / f"{addon_id}-{root.get('version')}.zip").write_bytes(zip_bytes)
        for tag in ("icon", "fanart"):
            for el in root.iter(tag):
                rel = (el.text or "").strip()
                if rel and f"{addon_id}/{rel}" in names:
                    dest = target / rel
                    dest.parent.mkdir(parents=True, exist_ok=True)
                    dest.write_bytes(z.read(f"{addon_id}/{rel}"))
    return root


def build(out=DIST, fetch=fetch_release_zip):
    config = json.loads((ROOT / "addons.json").read_text(encoding="utf-8"))
    if out.exists():
        shutil.rmtree(out)
    out.mkdir(parents=True)

    roots = [write_addon(pack_dir(ROOT / REPO_ADDON, REPO_ADDON), REPO_ADDON, out)]
    for entry in config["addons"]:
        roots.append(write_addon(fetch(entry["github"], entry["id"]), entry["id"], out))

    addons = ET.Element("addons")
    addons.extend(roots)
    ET.indent(addons, space="    ")
    xml = '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\n'
    data = (xml + ET.tostring(addons, encoding="unicode") + "\n").encode("utf-8")
    (out / "addons.xml").write_bytes(data)
    (out / "addons.xml.md5").write_text(hashlib.md5(data).hexdigest(), encoding="ascii")
    (out / ".nojekyll").write_text("")
    repo = roots[0]
    link = f"{REPO_ADDON}/{REPO_ADDON}-{repo.get('version')}.zip"
    (out / "index.html").write_text(
        '<!doctype html><meta charset="utf-8"><title>Stemajs Kodi-Repository</title>'
        f'<h1>Stemajs Kodi-Repository</h1><p><a href="{link}">{link}</a></p>\n',
        encoding="utf-8",
    )
    return [(r.get("id"), r.get("version")) for r in roots]


if __name__ == "__main__":
    for addon_id, version in build():
        print(f"{addon_id} {version}")
