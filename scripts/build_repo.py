#!/usr/bin/env python3
"""Baut das Kodi-Repository nach dist/.

Die Add-on-ZIPs werden aus den neuesten GitHub-Releases der in addons.json
gelisteten Projekte geladen. repository.stemaj wird aus dem Quellordner gepackt.
"""
import hashlib
import html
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


def fetch_release_zips(github, keep):
    """Lädt die ZIP-Assets der letzten `keep` Releases (neueste zuerst)."""
    api = f"https://api.github.com/repos/{github}/releases?per_page=30"
    releases = json.loads(http_get(api, "application/vnd.github+json"))
    zips = []
    for release in releases:
        if release["draft"] or release["prerelease"]:
            continue
        assets = [a for a in release["assets"] if a["name"].endswith(".zip")]
        if len(assets) != 1:
            raise SystemExit(f"{github}: Release {release['tag_name']} braucht genau ein ZIP-Asset")
        zips.append(http_get(assets[0]["browser_download_url"]))
        if len(zips) == keep:
            break
    if not zips:
        raise SystemExit(f"{github}: kein veröffentlichtes Release gefunden")
    return zips


def addon_id_of(zip_bytes):
    """Die Add-on-ID ist der einzige Top-Level-Ordner im ZIP."""
    with zipfile.ZipFile(io.BytesIO(zip_bytes)) as z:
        tops = {n.split("/", 1)[0] for n in z.namelist()}
    if len(tops) != 1:
        raise SystemExit(f"ZIP muss genau einen Top-Level-Ordner haben, gefunden: {sorted(tops)}")
    return tops.pop()


def pack_dir(src, addon_id):
    """Packt einen Add-on-Ordner als ZIP mit Top-Level-Ordner <addon_id>."""
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as z:
        for path in sorted(src.rglob("*")):
            if path.is_file():
                z.write(path, f"{addon_id}/{path.relative_to(src).as_posix()}")
    return buf.getvalue()


def write_addon(zip_bytes, addon_id, out, assets=True):
    """Prüft das ZIP, schreibt es (und mit assets=True icon/fanart) nach out/<id>/; liefert addon.xml."""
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
        for tag in ("icon", "fanart") if assets else ():
            for el in root.iter(tag):
                rel = (el.text or "").strip()
                if rel and f"{addon_id}/{rel}" in names:
                    dest = target / rel
                    dest.parent.mkdir(parents=True, exist_ok=True)
                    dest.write_bytes(z.read(f"{addon_id}/{rel}"))
    return root


def listing(title, names):
    """Schlichte Verzeichnisliste mit relativen Links; nur so kann Kodi sie als Quelle durchsuchen."""
    links = "\n".join(f'<a href="{html.escape(n)}">{html.escape(n)}</a><br>' for n in names)
    return (
        f'<!doctype html><meta charset="utf-8"><title>{html.escape(title)}</title>'
        f"<h1>{html.escape(title)}</h1>\n<pre>\n{links}\n</pre>\n"
    )


def build(out=DIST, fetch=fetch_release_zips):
    config = json.loads((ROOT / "addons.json").read_text(encoding="utf-8"))
    keep = config.get("keep_versions", 3)
    if out.exists():
        shutil.rmtree(out)
    out.mkdir(parents=True)

    sources = [(None, [pack_dir(ROOT / REPO_ADDON, REPO_ADDON)])]
    for entry in config["addons"]:
        sources.append((entry["github"], fetch(entry["github"], keep)))

    roots, entries = [], []
    for github, zips in sources:
        root = None
        for zip_bytes in zips:
            parsed = write_addon(zip_bytes, addon_id_of(zip_bytes), out, assets=root is None)
            root = root if root is not None else parsed
        roots.append(root)
        entries.append({"id": root.get("id"), "version": root.get("version")})

    addons = ET.Element("addons")
    addons.extend(roots)
    ET.indent(addons, space="    ")
    xml = '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\n'
    data = (xml + ET.tostring(addons, encoding="unicode") + "\n").encode("utf-8")
    (out / "addons.xml").write_bytes(data)
    (out / "addons.xml.md5").write_text(hashlib.md5(data).hexdigest(), encoding="ascii")
    (out / ".nojekyll").write_text("")
    for e in entries:
        zips = sorted(p.name for p in (out / e["id"]).glob("*.zip"))
        (out / e["id"] / "index.html").write_text(listing(e["id"], zips), encoding="utf-8")
    ids = [e["id"] + "/" for e in entries]
    (out / "index.html").write_text(listing("Stemajs Kodi-Repository", ids), encoding="utf-8")
    return [(e["id"], e["version"]) for e in entries]


if __name__ == "__main__":
    for addon_id, version in build():
        print(f"{addon_id} {version}")
