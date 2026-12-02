"""Brücke zwischen der Oberfläche und dem Konfigurator in der Handy-App.

Bildet die HTTP-Schnittstelle des PC-Servers (rckonfig/ui/server.py) auf Funktionsaufrufe ab.
Läuft im Rechen-Worker (Pyodide); Exporte landen als ZIP im Speicher statt in einem Ordner.
"""
import io
import json
import shutil
import zipfile
from pathlib import Path
from urllib.parse import parse_qs, urlparse

from rckonfig.ui.dienste import Dienste

_D = Dienste(Path("/rc"))
_ZIP: bytes = b""


def rufe(pfad: str, daten_json: str) -> str:
    global _ZIP
    daten = json.loads(daten_json)
    url = urlparse(pfad)
    try:
        if url.path == "/api/stammdaten":
            antwort = _D.stammdaten()
        elif url.path == "/api/projekt" and daten is None:
            antwort = _D.projekt_laden(parse_qs(url.query).get("name", [""])[0])
        elif url.path == "/api/projekt":
            antwort = _D.projekt_speichern(daten)
        elif url.path == "/api/berechnen":
            antwort = _D.berechnen(daten)
        elif url.path == "/api/export":
            name = (daten.get("konfig") or {}).get("name") or "rc-auto"
            ziel = Path("/tmp/export") / name
            shutil.rmtree(ziel, ignore_errors=True)
            daten = {**daten, "ziel": str(ziel)}
            antwort = _D.exportieren(daten)
            if antwort.get("ok"):
                puffer = io.BytesIO()
                with zipfile.ZipFile(puffer, "w", zipfile.ZIP_DEFLATED) as z:
                    for datei in sorted(ziel.iterdir()):
                        z.write(datei, f"{name}/{datei.name}")
                _ZIP = puffer.getvalue()
                antwort["zipname"] = f"{name}.zip"
                antwort["ordner"] = ""
        else:
            antwort = {"ok": False, "fehler": [f"Unbekannte Anfrage {url.path}"]}
    except Exception as e:  # noqa: BLE001 – Fehler gehen als Meldung an die Oberfläche
        import traceback

        traceback.print_exc()
        antwort = {"ok": False, "fehler": [f"Interner Fehler: {e}"]}
    return json.dumps(antwort, ensure_ascii=False)


def letztes_zip():
    return _ZIP


def mesh_bytes(schluessel: str):
    return _D.mesh(schluessel)
