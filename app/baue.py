"""Baut die Handy-App (installierbare Web-App, läuft offline) nach dist/app.

    python app/baue.py [--pyodide PFAD_ZUM_ENTPACKTEN_PYODIDE] [--cache ORDNER]

Was passiert:
  * Pyodide (Python für den Browser) – nur die benötigten Pakete werden übernommen
  * build123d samt OpenCascade als WebAssembly (Projekt OCP.wasm) von PyPI
  * der Konfigurator (rckonfig + Bibliothek + Vorgaben + Profile + Projekte) als rc.zip
  * die Oberfläche aus rckonfig/ui/static, ergänzt um Startbildschirm, Manifest und Service Worker

Das Ergebnis ist ein Ordner mit statischen Dateien. Er muss einmal über HTTPS ausgeliefert
werden (z. B. GitHub Pages); danach lässt sich die App auf dem Handy installieren und läuft offline.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import shutil
import subprocess
import sys
import tarfile
import urllib.request
import zipfile
from pathlib import Path

WURZEL = Path(__file__).resolve().parents[1]
APP = Path(__file__).resolve().parent

PYODIDE_VERSION = "314.0.8"  # Python 3.14, Plattform pyemscripten_2026_0
PYODIDE_URL = f"https://github.com/pyodide/pyodide/releases/download/{PYODIDE_VERSION}/pyodide-{PYODIDE_VERSION}.tar.bz2"

# Pakete aus der Pyodide-Distribution (Abhängigkeiten werden automatisch ergänzt)
PYODIDE_PAKETE = ["numpy", "scipy", "sympy", "scikit-learn", "requests", "ipython", "fonttools", "pyparsing",
                  "svgwrite", "pydantic", "pyyaml", "pillow", "platformdirs", "micropip", "packaging"]

# Reine Python-Wheels von PyPI (ohne Abhängigkeiten installiert, Versionen fest)
PYPI_REIN = ["build123d==0.13.0", "typing_extensions==4.16.0", "anytree==2.13.0", "ezdxf==1.4.5",
             "svgpathtools==1.8.0", "svgelements==1.9.6", "ocpsvg==0.7.0", "ocp_gordon==0.3.1",
             "trianglesolver==1.2", "webcolors==24.8.0", "bd_materials==0.2.6"]
# WebAssembly-Wheels aus dem Projekt OCP.wasm
PYPI_WASM = {"cadquery-ocp-novtk-OCP.wasm": "8.0.1.1.post202609241841", "lib3mf-OCP.wasm": "2.5.0.post202609241713"}
# Reihenfolge der Installation: CAD-Kern zuerst, build123d zuletzt
REIHENFOLGE = ["cadquery_ocp", "lib3mf", "typing_extensions", "anytree", "ezdxf", "svgpathtools", "svgelements",
               "ocpsvg", "ocp_gordon", "trianglesolver", "webcolors", "bd_materials", "build123d"]


def pyodide_holen(cache: Path) -> Path:
    ziel = cache / f"pyodide-{PYODIDE_VERSION}"
    if (ziel / "pyodide" / "pyodide-lock.json").exists():
        return ziel / "pyodide"
    archiv = cache / f"pyodide-{PYODIDE_VERSION}.tar.bz2"
    if not archiv.exists():
        print(f"Lade Pyodide {PYODIDE_VERSION} (ca. 340 MB) …")
        urllib.request.urlretrieve(PYODIDE_URL, archiv)
    with tarfile.open(archiv) as t:
        t.extractall(ziel, filter="data")
    return ziel / "pyodide"


def wheels_holen(cache: Path) -> list[str]:
    ordner = cache / "wheels"
    ordner.mkdir(parents=True, exist_ok=True)
    subprocess.run([sys.executable, "-m", "pip", "download", "-q", "--no-deps", "-d", str(ordner),
                    "--only-binary=:all:", "--python-version", "3.14", "--platform", "any", *PYPI_REIN], check=True)
    for name, version in PYPI_WASM.items():
        info = json.load(urllib.request.urlopen(f"https://pypi.org/pypi/{name}/{version}/json"))
        for f in info["urls"]:
            if f["filename"].endswith(".whl") and not (ordner / f["filename"]).exists():
                print("Lade", f["filename"])
                urllib.request.urlretrieve(f["url"], ordner / f["filename"])
    vorhanden = sorted(p.name for p in ordner.glob("*.whl"))
    ergebnis = []
    for schluessel in REIHENFOLGE:
        treffer = [w for w in vorhanden if w.lower().startswith(schluessel.lower())]
        if not treffer:
            raise SystemExit(f"Wheel für {schluessel} fehlt")
        ergebnis.append(treffer[-1])  # neueste Version
    return ergebnis


def pyodide_kopieren(quelle: Path, ziel: Path) -> list[str]:
    lock = json.loads((quelle / "pyodide-lock.json").read_text())
    pakete = lock["packages"]
    norm = lambda n: re.sub(r"[-_.]+", "-", n.lower())  # noqa: E731
    namen = {norm(k): k for k in pakete}
    gesehen: set[str] = set()

    def dazu(n: str) -> None:
        k = namen[norm(n)]
        if k in gesehen:
            return
        gesehen.add(k)
        for d in pakete[k]["depends"]:
            dazu(d)

    for n in PYODIDE_PAKETE:
        dazu(n)
    ziel.mkdir(parents=True)
    for k in gesehen:
        shutil.copy(quelle / pakete[k]["file_name"], ziel)
    for f in quelle.iterdir():
        if f.name.startswith(("pyodide.", "pyodide-lock", "python_stdlib")) and not f.name.endswith((".map", ".d.ts")):
            shutil.copy(f, ziel)
    return sorted(gesehen)


def rc_zip(ziel: Path) -> None:
    with zipfile.ZipFile(ziel, "w", zipfile.ZIP_DEFLATED) as z:
        for ordner in ("rckonfig", "bibliothek", "vorgaben", "profile", "projekte"):
            for f in sorted((WURZEL / ordner).rglob("*")):
                if f.is_dir() or "__pycache__" in f.parts or "vendor" in f.parts:
                    continue
                z.write(f, f.relative_to(WURZEL))
        for f in sorted((APP / "stub").rglob("*.py")):
            z.write(f, f.relative_to(APP / "stub"))


def symbole(ziel: Path) -> None:
    from PIL import Image, ImageDraw

    for groesse in (192, 512):
        bild = Image.new("RGB", (groesse, groesse), "#c45f1a")
        d = ImageDraw.Draw(bild)
        e = groesse / 32
        d.rounded_rectangle([5 * e, 12 * e, 27 * e, 19 * e], radius=2 * e, fill="#fff4ea")
        for cx in (10.5, 21.5):
            d.ellipse([(cx - 4.5) * e, (16.5 ) * e, (cx + 4.5) * e, (25.5) * e], fill="#2b2925")
            d.ellipse([(cx - 1.8) * e, (19.2) * e, (cx + 1.8) * e, (22.8) * e], fill="#c9c3b8")
        bild.save(ziel / f"symbol-{groesse}.png")


def index_html(ziel: Path) -> None:
    html = (WURZEL / "rckonfig/ui/static/index.html").read_text(encoding="utf-8")
    kopf = ('  <link rel="manifest" href="manifest.webmanifest">\n'
            '  <meta name="theme-color" content="#c45f1a">\n'
            '  <link rel="apple-touch-icon" href="symbol-192.png">\n'
            '  <link rel="stylesheet" href="app.css">\n')
    html = html.replace("</head>", kopf + "</head>", 1)
    html = html.replace('  <script type="module" src="static/app.js"></script>',
                        '  <script src="transport.js"></script>\n  <script type="module" src="static/app.js"></script>', 1)
    assert "transport.js" in html
    (ziel / "index.html").write_text(html, encoding="utf-8")


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--pyodide", type=Path, help="Ordner mit entpackter Pyodide-Distribution (pyodide/)")
    ap.add_argument("--cache", type=Path, default=WURZEL / ".app-cache")
    ap.add_argument("--ziel", type=Path, default=WURZEL / "dist" / "app")
    args = ap.parse_args()
    args.cache.mkdir(parents=True, exist_ok=True)
    quelle = args.pyodide or pyodide_holen(args.cache)

    ziel = args.ziel
    if ziel.exists():
        shutil.rmtree(ziel)
    ziel.mkdir(parents=True)
    pyodide_namen = pyodide_kopieren(quelle, ziel / "py")
    wheels = wheels_holen(args.cache)
    (ziel / "wheels").mkdir()
    for w in wheels:
        shutil.copy(args.cache / "wheels" / w, ziel / "wheels")
    shutil.copytree(WURZEL / "rckonfig/ui/static", ziel / "static")
    rc_zip(ziel / "rc.zip")
    index_html(ziel)
    for f in ("rechner.js", "transport.js", "bruecke.py", "app.css", "manifest.webmanifest"):
        shutil.copy(APP / f, ziel / f)
    symbole(ziel)
    (ziel / "pakete.json").write_text(json.dumps({"pyodide": PYODIDE_PAKETE, "wheels": wheels}, indent=1))

    dateien = sorted(str(p.relative_to(ziel)).replace("\\", "/") for p in ziel.rglob("*")
                     if p.is_file() and p.name not in ("sw.js",))
    pruef = hashlib.sha256()
    for d in dateien:
        pruef.update(d.encode())
        pruef.update((ziel / d).read_bytes())
    version = pruef.hexdigest()[:12]
    (ziel / "dateien.json").write_text(json.dumps(["./"] + dateien, indent=0))
    (ziel / "sw.js").write_text((APP / "sw.js").read_text().replace("__VERSION__", version))
    groesse = sum((ziel / d).stat().st_size for d in dateien) / 1e6
    print(f"App gebaut: {ziel}  ({len(dateien)} Dateien, {groesse:.0f} MB, Version {version})")
    print(f"Pyodide-Pakete: {len(pyodide_namen)}, Wheels: {len(wheels)}")


if __name__ == "__main__":
    main()
