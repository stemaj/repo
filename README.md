# Stemajs Kodi-Repository

Kodi-Addon-Repository, ausgeliefert über GitHub Pages: <https://stemaj.github.io/repo/>

## Installation

1. ZIP herunterladen: <https://stemaj.github.io/repo/repository.stemaj/repository.stemaj-1.0.0.zip>
2. In Kodi: *Addons → Aus ZIP-Datei installieren* (ggf. „Unbekannte Quellen“ erlauben).
3. *Addons → Aus Repository installieren → Stemajs Repo*.

## Enthaltene Addons

| Addon | Quelle |
|---|---|
| `plugin.video.landschleicher` | [stemaj/plugin.video.landschleicher](https://github.com/stemaj/plugin.video.landschleicher/releases) |

## Funktionsweise

- `addons.json` listet die Addons (GitHub-Repo je Addon). Es wird jeweils das neueste Release-ZIP verwendet (`<addon-id>-<version>.zip`).
- `repository.stemaj/` ist der Quellcode des Repository-Addons.
- `scripts/build_repo.py` prüft die ZIPs und erzeugt `dist/` (ZIPs, Icons, `addons.xml`, `addons.xml.md5`).
- `.github/workflows/publish.yml` testet, baut und veröffentlicht `dist/` auf GitHub Pages (nur manuell: Actions → Publish → Run workflow).

Neues Addon aufnehmen: Eintrag in `addons.json` ergänzen, pushen und den Workflow manuell starten. Neue Version: Release im Addon-Repo veröffentlichen, danach den Workflow manuell starten.

Lokal bauen: `python scripts/build_repo.py` · Tests: `python -m unittest discover -s tests`

Einmalig nötig: GitHub → Settings → Pages → Source: *GitHub Actions*.
