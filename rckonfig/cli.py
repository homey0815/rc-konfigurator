"""Kommandozeile.

    rckonfig bibliothek pruefen
    rckonfig bibliothek liste [kategorie]
    rckonfig bibliothek schema
    rckonfig felge konfigurationen/felge_5speichen.yaml [--ausgabe ausgabe] [--formate step,3mf]
    rckonfig toleranztest --mitnehmer generisch-sechskant-12mm-5mm --profil x2d-petg-04
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

import yaml
from pydantic import ValidationError

from .bibliothek import Bibliothek, finde_wurzel, schemas_schreiben
from .bibliothek.modelle import Mitnehmer
from .export import FORMATE, exportieren


def _bibliothek(args) -> Bibliothek:
    wurzel = Path(args.wurzel).resolve() if args.wurzel else finde_wurzel()
    return Bibliothek.laden(wurzel)


def _formate(text: str) -> tuple[str, ...]:
    return tuple(f.strip().lower() for f in text.split(",") if f.strip())


# ------------------------------------------------------------------ Befehle
def cmd_pruefen(args) -> int:
    bib = _bibliothek(args)
    anzahl = sum(len(v) for v in bib.teile.values())
    if bib.fehler:
        print(f"{len(bib.fehler)} Fehler gefunden:\n")
        for f in bib.fehler:
            print(f"  ✗ {f}")
        return 1
    print(f"✓ Bibliothek in Ordnung: {anzahl} Kaufteile, {len(bib.profile)} Druckprofile")
    return 0


def cmd_liste(args) -> int:
    bib = _bibliothek(args)
    kategorien = [args.kategorie] if args.kategorie else sorted(bib.teile)
    for kat in kategorien:
        teile = bib.teile.get(kat)
        if teile is None:
            print(f"Unbekannte Kategorie '{kat}'")
            return 1
        print(f"\n{kat} ({len(teile)})")
        for teil in teile.values():
            print(f"  {teil.id:<42} {teil.name}  [{teil.quelle}]")
    if not args.kategorie:
        print(f"\nprofile ({len(bib.profile)})")
        for p in bib.profile.values():
            print(f"  {p.id:<42} {p.name}  [{p.status}]")
    return 0


def cmd_schema(args) -> int:
    wurzel = Path(args.wurzel).resolve() if args.wurzel else finde_wurzel()
    for pfad in schemas_schreiben(wurzel / "schema"):
        print(f"  {pfad.relative_to(wurzel)}")
    return 0


def cmd_felge(args) -> int:
    from .generatoren.felge import FelgenKonfig, felge_aus_bibliothek

    bib = _bibliothek(args)
    if bib.fehler:
        print("Bibliothek fehlerhaft – erst 'rckonfig bibliothek pruefen' ausführen.")
        return 1
    with open(args.konfig, encoding="utf-8") as f:
        daten = yaml.safe_load(f) or {}
    try:
        konfig = FelgenKonfig.model_validate(daten)
    except ValidationError as e:
        print(f"Konfiguration ungültig ({args.konfig}):")
        for fehler in e.errors():
            print(f"  ✗ {'.'.join(map(str, fehler['loc']))}: {fehler['msg']}")
        return 1
    try:
        ergebnis = felge_aus_bibliothek(konfig, bib)
    except (ValueError, KeyError) as e:
        print(f"✗ {e}")
        return 1

    ziel = Path(args.ausgabe)
    dateien = exportieren(
        ergebnis.teil,
        ziel,
        konfig.name,
        _formate(args.formate),
        kennwerte=ergebnis.kennwerte,
        hinweise=ergebnis.hinweise,
    )
    print(f"✓ Felge '{konfig.name}' erzeugt")
    for k, v in ergebnis.kennwerte.items():
        print(f"    {k:<34} {v}")
    for h in ergebnis.hinweise:
        print(f"  ! {h}")
    print("  Dateien:")
    for d in dateien:
        print(f"    {d}")
    return 0


def cmd_toleranztest(args) -> int:
    from .generatoren.toleranztest import STANDARD_STUFEN, erzeuge_toleranztest

    bib = _bibliothek(args)
    try:
        mitnehmer = bib.teil("mitnehmer", args.mitnehmer, Mitnehmer)
        profil = bib.profil(args.profil)
    except KeyError as e:
        print(f"✗ {e.args[0]}")
        return 1
    stufen = (
        tuple(float(s) for s in args.stufen.split(",")) if args.stufen else STANDARD_STUFEN
    )
    teil = erzeuge_toleranztest(mitnehmer, profil, stufen)
    name = f"toleranztest_{profil.id}_{mitnehmer.id}"
    dateien = exportieren(teil, Path(args.ausgabe), name, _formate(args.formate))
    print(f"✓ Kalibrierkörper erzeugt (Zugaben: {', '.join(f'{s:.2f}' for s in stufen)} mm)")
    for d in dateien:
        print(f"    {d}")
    print(
        "\n  Drucken, echten Mitnehmer und Achse probieren, dann in "
        f"profile/{profil.id}.yaml\n  spiel_sechskant / spiel_bohrung eintragen und "
        "status: kalibriert setzen."
    )
    return 0


def cmd_ui(args) -> int:
    from .ui.server import starten

    wurzel = Path(args.wurzel).resolve() if args.wurzel else finde_wurzel()
    starten(wurzel, port=args.port, browser=not args.ohne_browser)
    return 0


def cmd_fahrzeug(args) -> int:
    from .ui.dienste import Dienste

    wurzel = Path(args.wurzel).resolve() if args.wurzel else finde_wurzel()
    with open(args.projekt, encoding="utf-8") as f:
        konfig = yaml.safe_load(f) or {}
    d = Dienste(wurzel)
    r = d.berechnen(konfig)
    if not r["ok"]:
        for fehler in r["fehler"]:
            print(f"  ✗ {fehler}")
        return 1
    for k, v in r["kennwerte"].items():
        print(f"    {k:<38} {v}")
    for h in r["hinweise"]:
        print(f"  ! {h}")
    auswahl = args.nur.split(",") if args.nur else None
    e = d.exportieren({"konfig": konfig, "auswahl": auswahl, "formate": _formate(args.formate),
                       "ziel": args.ausgabe})
    print(f"✓ {len(e['dateien'])} Dateien in {e['ordner']}")
    return 0


# ------------------------------------------------------------------ Parser
def parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="rckonfig", description="RC-Chassis-Konfigurator")
    p.add_argument("--wurzel", help="Projektordner (Standard: automatisch suchen)")
    unter = p.add_subparsers(dest="befehl", required=True)

    bib = unter.add_parser("bibliothek", help="Kaufteil-Bibliothek verwalten")
    bib_unter = bib.add_subparsers(dest="aktion", required=True)
    bib_unter.add_parser("pruefen", help="Alle Einträge prüfen").set_defaults(func=cmd_pruefen)
    liste = bib_unter.add_parser("liste", help="Einträge auflisten")
    liste.add_argument("kategorie", nargs="?")
    liste.set_defaults(func=cmd_liste)
    bib_unter.add_parser("schema", help="JSON-Schemas neu erzeugen").set_defaults(func=cmd_schema)

    felge = unter.add_parser("felge", help="Felge aus Konfigurationsdatei erzeugen")
    felge.add_argument("konfig", help="YAML-Datei, siehe konfigurationen/")
    felge.add_argument("--ausgabe", default="ausgabe")
    felge.add_argument("--formate", default=",".join(FORMATE))
    felge.set_defaults(func=cmd_felge)

    tol = unter.add_parser("toleranztest", help="Kalibrierkörper für ein Druckprofil")
    tol.add_argument("--mitnehmer", required=True)
    tol.add_argument("--profil", required=True)
    tol.add_argument("--stufen", help="Zugaben in mm, z. B. 0,0.1,0.2")
    tol.add_argument("--ausgabe", default="ausgabe")
    tol.add_argument("--formate", default="3mf")
    tol.set_defaults(func=cmd_toleranztest)

    ui = unter.add_parser("ui", help="Weboberfläche starten")
    ui.add_argument("--port", type=int, default=8765)
    ui.add_argument("--ohne-browser", action="store_true")
    ui.set_defaults(func=cmd_ui)

    fz = unter.add_parser("fahrzeug", help="Komplettes Fahrzeug aus einer Projektdatei exportieren")
    fz.add_argument("projekt", help="YAML-Datei, z. B. projekte/beispiel.yaml")
    fz.add_argument("--ausgabe", default="", help="Zielordner (Standard: ausgabe/<name>)")
    fz.add_argument("--formate", default="3mf", help="step, 3mf, stl, sammel")
    fz.add_argument("--nur", help="nur diese Druckteil-IDs, kommagetrennt")
    fz.set_defaults(func=cmd_fahrzeug)
    return p


def main(argv: list[str] | None = None) -> int:
    args = parser().parse_args(argv)
    return args.func(args)


if __name__ == "__main__":
    sys.exit(main())
