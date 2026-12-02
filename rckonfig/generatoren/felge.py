"""Felgen-Generator.

Kette: Reifen (Kaufteil) -> Felgenbett, Mitnehmer (Kaufteil) -> Nabe,
Druckprofil -> Passungen, Design -> Speichen/Scheibe.

Koordinaten und Druckausrichtung
--------------------------------
Die Felge wird so erzeugt, wie sie gedruckt wird: Außenseite (Sichtseite) liegt
auf dem Druckbett bei z = 0, die Achse zeigt in +z (Richtung Fahrzeugmitte).
- Felgenbett, Speichen und Nabe wachsen senkrecht vom Bett aus -> keine Stützen.
- Das innere Felgenhorn hat unten eine 45°-Fase -> druckt ohne Stützen.
- Die Sechskant-Tasche öffnet sich nach oben (Innenseite).

Einpresstiefe (ET)
------------------
Abstand von der Felgenmitte zur Anlagefläche des Mitnehmers (Boden der
Sechskant-Tasche). Positiv = Anlagefläche liegt weiter außen -> Rad sitzt
weiter innen, Spur wird schmaler. Wie beim echten Auto.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field
from typing import Optional

from build123d import (
    Align,
    Axis,
    Cylinder,
    Part,
    Plane,
    Polygon,
    Pos,
    RegularPolygon,
    extrude,
    make_face,
    revolve,
)
from pydantic import BaseModel, ConfigDict, Field

from ..bibliothek import Bibliothek, Druckprofil, Mitnehmer, Reifen
from .felgen_designs import DesignRaum, FelgenDesign, Speichen, erzeuge_design

UNTEN = (Align.CENTER, Align.CENTER, Align.MIN)
STECKSCHLUESSEL_WAND = 1.5  # mm pro Seite, Platz für die Nuss in der Senkung


class FelgenKonfig(BaseModel):
    """Eingabe für den Generator – typischerweise aus einer YAML-Datei."""

    model_config = ConfigDict(extra="forbid")

    name: str = Field("felge", description="Dateiname der Ausgabe (ohne Endung)")
    reifen: str = Field(..., description="id aus bibliothek/reifen")
    mitnehmer: str = Field(..., description="id aus bibliothek/mitnehmer")
    druckprofil: str = Field(..., description="id aus profile/")
    einpresstiefe: float = Field(0.0, description="mm, siehe Moduldoku")
    design: FelgenDesign = Field(default_factory=Speichen)

    # Feineinstellungen – Standardwerte passen für 1:10
    felgenbreite: Optional[float] = Field(None, gt=0, description="mm, leer = Reifenbreite")
    bett_wand: float = Field(1.6, gt=0, description="mm, Wandstärke Felgenbett")
    horn_hoehe: float = Field(1.2, ge=0, description="mm, Horn über Wulstsitz")
    horn_breite: float = Field(1.2, gt=0, description="mm, Horn in Achsrichtung")
    design_tiefe: float = Field(4.0, gt=0, description="mm, Dicke von Speichen/Scheibe")
    nabe_wand: float = Field(1.6, gt=0, description="mm, Wand um Tasche bzw. Senkung")
    klemmwand: float = Field(2.5, gt=0, description="mm, Boden zwischen Radmutter und Mitnehmer")
    taschen_untermass: float = Field(
        0.3, ge=0, description="mm, Tasche flacher als der Mitnehmer -> Nabe läuft frei"
    )


@dataclass
class FelgenErgebnis:
    teil: Part
    kennwerte: dict[str, float | str]
    hinweise: list[str] = field(default_factory=list)


def felge_aus_bibliothek(konfig: FelgenKonfig, bib: Bibliothek) -> FelgenErgebnis:
    return erzeuge_felge(
        konfig,
        reifen=bib.teil("reifen", konfig.reifen, Reifen),
        mitnehmer=bib.teil("mitnehmer", konfig.mitnehmer, Mitnehmer),
        profil=bib.profil(konfig.druckprofil),
    )


def erzeuge_felge(
    k: FelgenKonfig, *, reifen: Reifen, mitnehmer: Mitnehmer, profil: Druckprofil
) -> FelgenErgebnis:
    ergebnis = erzeuge_felge_werte(
        k,
        sitz_d=reifen.innendurchmesser,
        breite=k.felgenbreite or reifen.breite,
        mitnehmer=mitnehmer,
        profil=profil,
        aufziehen=reifen.befestigung == "aufziehen",
    )
    ergebnis.kennwerte["reifen"] = reifen.id
    ergebnis.kennwerte["rad_aussendurchmesser_mm"] = reifen.aussendurchmesser
    return ergebnis


def erzeuge_felge_werte(
    k: FelgenKonfig,
    *,
    sitz_d: float,
    breite: float,
    mitnehmer: Mitnehmer,
    profil: Druckprofil,
    aufziehen: bool = False,
) -> FelgenErgebnis:
    """Wie erzeuge_felge, aber mit direkt übergebenen Maßen (z. B. für gedruckte Reifen)."""
    hinweise: list[str] = []

    # ---------------------------------------------------------- Grundmaße
    r_sitz = sitz_d / 2  # Wulstsitz = Außenradius Felgenbett
    r_horn = r_sitz + k.horn_hoehe
    r_bett_innen = r_sitz - k.bett_wand
    hb = k.horn_breite

    if 2 * hb + k.horn_hoehe >= breite:
        raise ValueError("Felge zu schmal für die gewählten Hörner")
    if k.bett_wand < profil.min_wandstaerke:
        hinweise.append(
            f"Bettwand {k.bett_wand} mm liegt unter der Mindestwand des Profils "
            f"({profil.min_wandstaerke} mm)"
        )

    # Mitnehmer-Tasche
    sw_tasche = mitnehmer.schluesselweite + profil.spiel_sechskant
    r_tasche_ecke = sw_tasche / 2 / math.cos(math.radians(30))
    tasche_tiefe = mitnehmer.dicke - k.taschen_untermass

    # Radmutter-Senkung (Platz für Steckschlüssel)
    r_senkung = (
        mitnehmer.radmutter_schluesselweite / 2 / math.cos(math.radians(30))
        + STECKSCHLUESSEL_WAND
    )
    r_bohrung = (mitnehmer.achse_durchmesser + profil.spiel_bohrung) / 2

    r_nabe = max(r_tasche_ecke, r_senkung) + k.nabe_wand

    # Lage der Anlagefläche (z gemessen von der Außenseite)
    z_anlage = breite / 2 - k.einpresstiefe
    z_nabe_ende = z_anlage + tasche_tiefe
    senkung_tiefe = z_anlage - k.klemmwand

    # ---------------------------------------------------------- Prüfungen
    if r_nabe + profil.min_wandstaerke > r_bett_innen:
        raise ValueError(
            f"Nabe (Ø{2 * r_nabe:.1f} mm) passt nicht ins Felgenbett (innen Ø{2 * r_bett_innen:.1f} mm)"
        )
    if senkung_tiefe < 0:
        et_max = breite / 2 - k.klemmwand
        raise ValueError(
            f"Einpresstiefe {k.einpresstiefe:+.1f} mm zu groß: Anlagefläche läge außerhalb "
            f"der Felge. Maximal ca. {et_max:+.1f} mm."
        )
    if z_nabe_ende > breite:
        hinweise.append(
            f"Nabe steht {z_nabe_ende - breite:.1f} mm über die Felgeninnenseite hinaus – "
            "Freigang zum Achsschenkel prüfen."
        )
    if z_anlage < k.design_tiefe:
        hinweise.append(
            "Anlagefläche liegt innerhalb der Speichenebene – Nabe ist sehr kurz, Speichen "
            "tragen direkt."
        )
    if aufziehen:
        hinweise.append(
            "Reifen wird nur aufgezogen: Sitz vor dem Serien-Druck mit einem Testring prüfen."
        )
    if profil.status != "kalibriert":
        hinweise.append(
            f"Druckprofil '{profil.id}' ist noch nicht kalibriert – Passungen sind Startwerte."
        )

    # ---------------------------------------------------------- Felgenbett
    # Querschnitt (r, z) um die Z-Achse drehen.
    fase = k.horn_hoehe  # 45°: radial = axial
    profil_punkte = [
        (r_bett_innen, 0),
        (r_horn, 0),
        (r_horn, hb),
        (r_sitz, hb),
        (r_sitz, breite - hb - fase),
        (r_horn, breite - hb),
        (r_horn, breite),
        (r_bett_innen, breite),
    ]
    querschnitt = make_face(Plane.XZ * Polygon(*profil_punkte, align=None).wire())
    bett = revolve(querschnitt, Axis.Z)

    # ---------------------------------------------------------- Nabe
    nabe = Cylinder(r_nabe, z_nabe_ende, align=UNTEN)

    # ---------------------------------------------------------- Design
    raum = DesignRaum(
        r_nabe=r_nabe,
        r_bett_innen=r_bett_innen,
        tiefe=min(k.design_tiefe, breite),
        min_wand=profil.min_wandstaerke,
    )
    design_koerper = erzeuge_design(k.design, raum)

    felge = bett + nabe + design_koerper

    # ---------------------------------------------------------- Ausschnitte
    sechskant = Pos(0, 0, z_anlage) * extrude(
        RegularPolygon(sw_tasche / 2, 6, major_radius=False), amount=tasche_tiefe + 1.0
    )
    bohrung = Cylinder(r_bohrung, z_anlage + 0.01, align=UNTEN)
    felge = felge - sechskant - bohrung
    if senkung_tiefe > 0:
        felge -= Cylinder(r_senkung, senkung_tiefe, align=UNTEN)

    # ---------------------------------------------------------- Kennwerte
    volumen_cm3 = felge.volume / 1000
    kennwerte: dict[str, float | str] = {
        "mitnehmer": mitnehmer.id,
        "druckprofil": profil.id,
        "design": k.design.typ,
        "felgenbreite_mm": round(breite, 2),
        "wulstsitz_durchmesser_mm": round(2 * r_sitz, 2),
        "horn_durchmesser_mm": round(2 * r_horn, 2),
        "einpresstiefe_mm": k.einpresstiefe,
        "anlageflaeche_ab_aussenseite_mm": round(z_anlage, 2),
        "nabe_ueberstand_innen_mm": round(max(0.0, z_nabe_ende - breite), 2),
        "sechskant_tasche_sw_mm": round(sw_tasche, 3),
        "achsbohrung_mm": round(2 * r_bohrung, 3),
        "radmutter_senkung_d_mm": round(2 * r_senkung, 2),
        "radmutter_senkung_tiefe_mm": round(max(0.0, senkung_tiefe), 2),
        "volumen_cm3": round(volumen_cm3, 2),
        "gewicht_g_vollmaterial": round(volumen_cm3 * profil.dichte, 1),
    }
    return FelgenErgebnis(teil=felge, kennwerte=kennwerte, hinweise=hinweise)
