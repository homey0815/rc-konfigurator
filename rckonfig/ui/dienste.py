"""Logik hinter der Weboberfläche – ohne HTTP, damit sie testbar bleibt."""

from __future__ import annotations

import csv
import hashlib
import io
import json
import struct
import threading
from collections import OrderedDict
from pathlib import Path

import yaml

from ..bibliothek import Bibliothek
from ..bibliothek.modelle import KATEGORIE_NAMEN, ROLLEN, ROLLEN_NAMEN
from ..export import exportieren
from ..fahrzeug import ANTRIEBE, BAUGRUPPEN, Ergebnis, FahrzeugKonfig, KonfigFehler, baue_fahrzeug
from ..fahrzeug.konfig import benoetigte_rollen
from ..fahrzeug.montage import als_markdown, anleitung

_SPERRE = threading.Lock()  # build123d/OCCT nicht parallel benutzen


def kurzinfo(teil) -> str:
    """Eine Zeile mit den wichtigsten Maßen – für die Auswahllisten."""
    k = teil.kategorie
    g = lambda v: f"{v:g}"  # noqa: E731
    if k == "reifen":
        return f"Ø{g(teil.aussendurchmesser)} × {g(teil.breite)} mm, innen Ø{g(teil.innendurchmesser)}"
    if k == "felge":
        return f"Sitz Ø{g(teil.sitz_durchmesser)}, {g(teil.breite)} mm breit, ET {g(teil.einpresstiefe)}, {g(teil.mitnehmer_sw)}-mm-Sechskant"
    if k == "mitnehmer":
        return f"SW {g(teil.schluesselweite)} × {g(teil.dicke)} mm, Achse {teil.achse_gewinde}"
    if k == "lager":
        return f"{g(teil.innen)} × {g(teil.aussen)} × {g(teil.breite)} mm"
    if k == "motor":
        return f"Ø{g(teil.durchmesser)} × {g(teil.laenge)} mm, {g(teil.kv)} KV, Welle {g(teil.welle_d)} mm"
    if k in ("ritzel", "hauptzahnrad"):
        return f"Modul {g(teil.modul)}, {teil.zaehne} Zähne"
    if k in ("regler", "empfaenger", "akku"):
        extra = f", {teil.zellen}S {g(teil.kapazitaet)} mAh" if k == "akku" else ""
        return f"{g(teil.laenge)} × {g(teil.breite)} × {g(teil.hoehe)} mm{extra}"
    if k == "servo":
        return f"{g(teil.laenge)} × {g(teil.breite)} × {g(teil.hoehe)} mm"
    if k == "daempfer":
        return f"{g(teil.laenge)} mm Auge–Auge, {g(teil.hub)} mm Hub"
    if k == "differential":
        return f"{g(teil.breite)} mm breit, Riemenscheibe {teil.riemenscheibe_zaehne} Z ({g(teil.riemen_teilung)} mm)"
    if k == "riemenscheibe":
        return f"{teil.zaehne} Z, Teilung {g(teil.teilung)} mm, Bohrung {g(teil.bohrung)} mm"
    if k == "riemen":
        return f"{teil.profil}, {g(teil.breite)} mm breit, {min(teil.zaehne)}–{max(teil.zaehne)} Z"
    if k == "antriebswelle":
        return f"{teil.art.upper() if teil.art == 'cvd' else 'Knochen'}, {g(teil.laenge)} mm"
    return ""


class Dienste:
    def __init__(self, wurzel: Path):
        self.wurzel = wurzel
        self._cache: OrderedDict[str, tuple[Ergebnis, bytes, list]] = OrderedDict()

    # ---------------------------------------------------------------- Daten
    def bibliothek(self) -> Bibliothek:
        return Bibliothek.laden(self.wurzel)

    def stammdaten(self) -> dict:
        bib = self.bibliothek()
        rollen_bedingung = {"reifen": ("reifen", "kaufen"), "felge": ("felgen", "kaufen"),
                            "riemenscheibe": ("riemenscheibe", "kaufen")}
        return {
            "bibliothek_fehler": [str(f) for f in bib.fehler],
            "massstaebe": [
                {"massstab": v.massstab, "name": v.name, "radstand": v.radstand, "spur": v.spur,
                 "bodenfreiheit": v.bodenfreiheit, "rad_aussendurchmesser": v.rad_aussendurchmesser,
                 "kaufteile": v.kaufteile, "notiz": v.notiz}
                for v in sorted(bib.vorgaben.values(), key=lambda v: int(v.massstab.split(":")[1]))
            ],
            "antriebe": [a.__dict__ for a in ANTRIEBE],
            "baugruppen": [
                {"id": b.id, "name": b.name, "gruppe": b.gruppe, "optionen": list(b.optionen),
                 "geplant": list(b.geplant), "standard": b.standard, "beschreibung": b.beschreibung}
                for b in BAUGRUPPEN
            ],
            "rollen": [
                {"rolle": r, "name": ROLLEN_NAMEN[r], "kategorie": k,
                 "bedingung": rollen_bedingung.get(r)}
                for r, k in ROLLEN.items()
            ],
            "kategorien": KATEGORIE_NAMEN,
            "kaufteile": {
                kat: [
                    {"id": t.id, "name": t.name, "massstab": t.massstab, "quelle": t.quelle,
                     "hersteller": t.hersteller, "notiz": t.notiz, "info": kurzinfo(t),
                     "link": t.link, "geschaetzt": t.geschaetzt}
                    for t in teile.values()
                ]
                for kat, teile in bib.teile.items()
            },
            "profile": [{"id": p.id, "name": p.name, "status": p.status} for p in bib.profile.values()],
            "projekte": self.projekte(),
        }

    # ---------------------------------------------------------------- Rechnen
    @staticmethod
    def _schluessel(konfig: FahrzeugKonfig) -> str:
        return hashlib.sha1(konfig.model_dump_json().encode()).hexdigest()[:16]

    def berechnen(self, daten: dict) -> dict:
        try:
            konfig = FahrzeugKonfig.model_validate(daten)
        except Exception as e:  # Pydantic-Fehler lesbar machen
            return {"ok": False, "fehler": [str(e)]}
        key = self._schluessel(konfig)
        with _SPERRE:
            if key not in self._cache:
                bib = self.bibliothek()
                try:
                    ergebnis = baue_fahrzeug(konfig, bib)
                except KonfigFehler as e:
                    return {"ok": False, "fehler": e.gruende}
                mesh, index = _meshes(ergebnis)
                self._cache[key] = (ergebnis, mesh, index)
                while len(self._cache) > 6:
                    self._cache.popitem(last=False)
            ergebnis, _, index = self._cache[key]
        a = ergebnis.aufgeloest
        return {
            "ok": True,
            "schluessel": key,
            "hinweise": ergebnis.hinweise,
            "kennwerte": ergebnis.kennwerte,
            "gewaehlt": {r: t.id for r, t in a.teile.items()},
            "rollen": benoetigte_rollen(konfig.antrieb, a.bezug),
            "druckteile": [
                {"id": d.id, "name": d.name, "baugruppe": d.baugruppe, "menge": d.menge,
                 "gewicht_g": d.gewicht_g, "masse": d.masse, "bett_ok": d.bett_ok,
                 "druck": d.empfehlung.kurz() if d.empfehlung else "",
                 "druck_hinweis": d.empfehlung.hinweis if d.empfehlung else ""}
                for d in ergebnis.druckteile
            ],
            "kaufliste": [p.__dict__ for p in ergebnis.kaufliste],
            "montage": [{"titel": m.titel, "text": m.text, "teile": m.teile} for m in anleitung(ergebnis)],
            "kinematik": [
                [round(p.federweg, 2), round(p.sturz, 3), round(p.vorspur, 3)]
                for p in ergebnis.layout.kinematik.kurve
            ],
            "vorschau": index,
        }

    def mesh(self, key: str) -> bytes | None:
        eintrag = self._cache.get(key)
        return eintrag[1] if eintrag else None

    # ---------------------------------------------------------------- Export
    def exportieren(self, daten: dict) -> dict:
        konfig = FahrzeugKonfig.model_validate(daten["konfig"])
        key = self._schluessel(konfig)
        if key not in self._cache:
            r = self.berechnen(daten["konfig"])
            if not r["ok"]:
                return {"ok": False, "fehler": r["fehler"]}
        ergebnis = self._cache[key][0]
        auswahl = set(daten.get("auswahl") or [d.id for d in ergebnis.druckteile])
        formate = tuple(daten.get("formate") or ("3mf",))
        ziel_text = (daten.get("ziel") or "").strip() or f"ausgabe/{konfig.name}"
        ziel = Path(ziel_text)
        if not ziel.is_absolute():
            ziel = self.wurzel / ziel
        ziel.mkdir(parents=True, exist_ok=True)

        dateien: list[str] = []
        teile = [d for d in ergebnis.druckteile if d.id in auswahl]
        with _SPERRE:
            einzel = tuple(f for f in formate if f != "sammel")
            for d in teile:
                name = f"{d.id}_{d.menge}x"
                if einzel:
                    dateien += [str(p) for p in exportieren(d.druck, ziel, name, einzel)]
            if "sammel" in formate and teile:
                from build123d import Mesher

                m = Mesher()
                for d in teile:
                    for i in range(d.menge):
                        m.add_shape(d.druck, linear_deflection=0.01, angular_deflection=0.1,
                                    part_number=f"{d.id}-{i + 1}")
                pfad = ziel / f"{konfig.name}_alle_druckteile.3mf"
                m.write(str(pfad))
                dateien.append(str(pfad))
        dateien += self._stueckliste(ergebnis, ziel, teile)
        (ziel / "montageanleitung.md").write_text(als_markdown(anleitung(ergebnis), konfig.name) + "\n",
                                                  encoding="utf-8")
        dateien.append(str(ziel / "montageanleitung.md"))
        (ziel / "projekt.yaml").write_text(
            yaml.safe_dump(konfig.model_dump(exclude_defaults=True), allow_unicode=True, sort_keys=False),
            encoding="utf-8",
        )
        dateien.append(str(ziel / "projekt.yaml"))
        return {"ok": True, "ordner": str(ziel), "dateien": [Path(d).name for d in dateien]}

    def _stueckliste(self, e: Ergebnis, ziel: Path, teile) -> list[str]:
        md = [f"# Stückliste {e.konfig.name}", ""]
        md += ["## Kennwerte", ""] + [f"- **{k}:** {v}" for k, v in e.kennwerte.items()] + [""]
        md += ["## Druckteile", "",
               "| Teil | Menge | Maße (mm) | Gewicht je Stück | Druck | Hinweis |",
               "|---|---|---|---|---|---|"]
        for d in teile:
            emp = d.empfehlung
            md.append(f"| {d.name} | {d.menge} | {d.masse[0]} × {d.masse[1]} × {d.masse[2]} | {d.gewicht_g} g | "
                      f"{emp.kurz() if emp else ''} | {emp.hinweis if emp else ''} |")
        md += ["", "## Kaufteile", "", "| Teil | Menge | Quelle | Hinweis |", "|---|---|---|---|"]
        for p in e.kaufliste:
            if p.gruppe == "Kaufteil":
                name = f"[{p.bezeichnung}]({p.link})" if p.link else p.bezeichnung
                md.append(f"| {name} | {p.menge} | {p.quelle or ''} | {p.hinweis} |")
        md += ["", "## Normteile", "", "| Teil | Menge |", "|---|---|"]
        for p in e.kaufliste:
            if p.gruppe == "Normteil":
                md.append(f"| {p.bezeichnung} | {p.menge} |")
        if e.hinweise:
            md += ["", "## Hinweise", ""] + [f"- {h}" for h in e.hinweise]
        (ziel / "stueckliste.md").write_text("\n".join(md) + "\n", encoding="utf-8")

        puffer = io.StringIO()
        w = csv.writer(puffer, delimiter=";")
        w.writerow(["Art", "Bezeichnung", "Menge", "Bibliotheks-ID", "Quelle", "Hinweis", "Link"])
        for d in teile:
            emp = d.empfehlung
            w.writerow(["Druckteil", d.name, d.menge, d.id, emp.kurz() if emp else "", emp.hinweis if emp else ""])
        for p in e.kaufliste:
            w.writerow([p.gruppe, p.bezeichnung, p.menge, p.teil_id or "", p.quelle or "", p.hinweis, p.link or ""])
        # BOM mit UTF-8-Kennung, damit Excel Umlaute richtig zeigt
        (ziel / "stueckliste.csv").write_text(puffer.getvalue(), encoding="utf-8-sig")
        return [str(ziel / "stueckliste.md"), str(ziel / "stueckliste.csv")]

    # ---------------------------------------------------------------- Projekte
    def projekte(self) -> list[str]:
        ordner = self.wurzel / "projekte"
        return sorted(p.stem for p in ordner.glob("*.yaml")) if ordner.is_dir() else []

    def projekt_laden(self, name: str) -> dict:
        pfad = self.wurzel / "projekte" / f"{Path(name).name}.yaml"
        return yaml.safe_load(pfad.read_text(encoding="utf-8")) or {}

    def projekt_speichern(self, daten: dict) -> dict:
        konfig = FahrzeugKonfig.model_validate(daten)
        ordner = self.wurzel / "projekte"
        ordner.mkdir(exist_ok=True)
        pfad = ordner / f"{konfig.name}.yaml"
        pfad.write_text(
            yaml.safe_dump(konfig.model_dump(exclude_defaults=True), allow_unicode=True, sort_keys=False),
            encoding="utf-8",
        )
        return {"ok": True, "datei": str(pfad.relative_to(self.wurzel)), "projekte": self.projekte()}


def _meshes(e: Ergebnis) -> tuple[bytes, list[dict]]:
    """Alle Vorschaukörper als ein Binärblock: je Körper float32-Positionen + uint32-Indizes."""
    teile, index, offset = [], [], 0
    for k in e.vorschau:
        try:
            punkte, dreiecke = k.koerper.tessellate(0.15 * e.layout.s, 0.35)
        except Exception:
            continue
        pos = struct.pack(f"<{len(punkte) * 3}f", *(c for p in punkte for c in (p.X, p.Y, p.Z)))
        idx = struct.pack(f"<{len(dreiecke) * 3}I", *(i for d in dreiecke for i in d))
        index.append({"id": k.id, "name": k.name, "art": k.art, "baugruppe": k.baugruppe,
                      "farbe": k.farbe, "pos": [offset, len(punkte)],
                      "idx": [offset + len(pos), len(dreiecke)]})
        teile += [pos, idx]
        offset += len(pos) + len(idx)
    return b"".join(teile), index
