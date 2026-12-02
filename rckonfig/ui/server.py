"""Lokaler Webserver für die Oberfläche. Lauscht nur auf 127.0.0.1 – nichts verlässt den Rechner."""

from __future__ import annotations

import json
import mimetypes
import os
import subprocess
import sys
import threading
import traceback
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlparse

from .dienste import Dienste

STATIC = Path(__file__).parent / "static"
mimetypes.add_type("text/javascript", ".js")


def ordner_oeffnen(pfad: Path) -> None:
    if sys.platform.startswith("win"):
        os.startfile(str(pfad))  # type: ignore[attr-defined]
    elif sys.platform == "darwin":
        subprocess.Popen(["open", str(pfad)])
    else:
        subprocess.Popen(["xdg-open", str(pfad)])


def handler_fuer(dienste: Dienste):
    class Handler(BaseHTTPRequestHandler):
        server_version = "RC-Konfigurator"

        def log_message(self, fmt, *args):  # ruhige Konsole
            if args and "/api/" in str(args[0]):
                sys.stderr.write("  " + fmt % args + "\n")

        # -------------------------------------------------------------- Antworten
        def _json(self, daten, status=200):
            roh = json.dumps(daten, ensure_ascii=False).encode("utf-8")
            self.send_response(status)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Content-Length", str(len(roh)))
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(roh)

        def _bytes(self, roh: bytes, typ: str):
            self.send_response(200)
            self.send_header("Content-Type", typ)
            self.send_header("Content-Length", str(len(roh)))
            self.end_headers()
            self.wfile.write(roh)

        def _body(self) -> dict:
            laenge = int(self.headers.get("Content-Length") or 0)
            return json.loads(self.rfile.read(laenge) or b"{}") if laenge else {}

        # -------------------------------------------------------------- GET
        def do_GET(self):
            url = urlparse(self.path)
            try:
                if url.path in ("/", "/index.html"):
                    return self._datei(STATIC / "index.html")
                if url.path.startswith("/static/"):
                    pfad = (STATIC / url.path[len("/static/"):]).resolve()
                    if STATIC.resolve() in pfad.parents and pfad.is_file():
                        return self._datei(pfad)
                    return self.send_error(404)
                if url.path == "/api/stammdaten":
                    return self._json(dienste.stammdaten())
                if url.path.startswith("/api/mesh/"):
                    roh = dienste.mesh(url.path.rsplit("/", 1)[-1])
                    if roh is None:
                        return self.send_error(404)
                    return self._bytes(roh, "application/octet-stream")
                if url.path == "/api/projekt":
                    name = parse_qs(url.query).get("name", [""])[0]
                    return self._json(dienste.projekt_laden(name))
                self.send_error(404)
            except Exception as e:
                traceback.print_exc()
                self._json({"ok": False, "fehler": [f"Interner Fehler: {e}"]}, 500)

        def _datei(self, pfad: Path):
            typ = mimetypes.guess_type(str(pfad))[0] or "application/octet-stream"
            self._bytes(pfad.read_bytes(), typ)

        # -------------------------------------------------------------- POST
        def do_POST(self):
            url = urlparse(self.path)
            try:
                daten = self._body()
                if url.path == "/api/berechnen":
                    return self._json(dienste.berechnen(daten))
                if url.path == "/api/export":
                    return self._json(dienste.exportieren(daten))
                if url.path == "/api/projekt":
                    return self._json(dienste.projekt_speichern(daten))
                if url.path == "/api/ordner":
                    pfad = Path(daten.get("pfad", ""))
                    if pfad.is_dir():
                        ordner_oeffnen(pfad)
                        return self._json({"ok": True})
                    return self._json({"ok": False, "fehler": ["Ordner nicht gefunden"]})
                self.send_error(404)
            except Exception as e:
                traceback.print_exc()
                self._json({"ok": False, "fehler": [f"Interner Fehler: {e}"]}, 500)

    return Handler


def starten(wurzel: Path, port: int = 8765, browser: bool = True) -> None:
    dienste = Dienste(wurzel)
    server = None
    for p in range(port, port + 20):
        try:
            server = ThreadingHTTPServer(("127.0.0.1", p), handler_fuer(dienste))
            break
        except OSError:
            continue
    if server is None:
        raise SystemExit("Kein freier Port gefunden (8765–8784).")
    url = f"http://127.0.0.1:{server.server_address[1]}/"
    print(f"\n  RC-Konfigurator läuft: {url}")
    print("  Zum Beenden dieses Fenster schließen oder Strg+C drücken.\n")
    if browser:
        threading.Timer(0.8, lambda: webbrowser.open(url)).start()
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()
