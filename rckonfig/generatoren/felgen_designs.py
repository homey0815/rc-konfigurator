"""Felgendesigns: die Geometrie zwischen Nabe und Felgenbett.

Jedes Design ist ein Parameter-Modell (mit Feld `typ`) plus eine Funktion, die
den Designkörper erzeugt. Neues Design hinzufügen:
  1. Modell mit `typ: Literal["meinname"]` anlegen,
  2. Funktion mit @design("meinname") registrieren,
  3. Modell in `FelgenDesign` (Union unten) eintragen.

Alle Designs beginnen bei z = 0 (Außenseite der Felge, liegt auf dem Druckbett)
und gehen bis z = tiefe. Dadurch ist jedes Design ohne Stützmaterial druckbar.
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Annotated, Callable, Literal, Optional, Union

from build123d import Align, Cylinder, Part, Pos
from pydantic import BaseModel, ConfigDict, Field


@dataclass(frozen=True)
class DesignRaum:
    """Der Raum, den ein Design füllen darf."""

    r_nabe: float  # Außenradius der Nabe
    r_bett_innen: float  # Innenradius des Felgenbetts
    tiefe: float  # Höhe des Designs ab Außenseite (z = 0)
    min_wand: float


class _DesignBasis(BaseModel):
    model_config = ConfigDict(extra="forbid")


class Speichen(_DesignBasis):
    typ: Literal["speichen"] = "speichen"
    anzahl: int = Field(5, ge=3, le=20)
    breite: float = Field(4.0, gt=0, description="mm, Speichenbreite")
    breite_aussen: Optional[float] = Field(
        None, gt=0, description="mm, Breite am Felgenbett (für konische Speichen)"
    )


class Lochscheibe(_DesignBasis):
    typ: Literal["lochscheibe"] = "lochscheibe"
    anzahl: int = Field(6, ge=3, le=24)
    loch_durchmesser: Optional[float] = Field(None, gt=0, description="mm, leer = automatisch")


class Vollscheibe(_DesignBasis):
    typ: Literal["vollscheibe"] = "vollscheibe"


FelgenDesign = Annotated[Union[Speichen, Lochscheibe, Vollscheibe], Field(discriminator="typ")]

_REGISTER: dict[str, Callable[[object, DesignRaum], Part]] = {}


def design(name: str):
    def deko(fn):
        _REGISTER[name] = fn
        return fn

    return deko


def erzeuge_design(parameter: _DesignBasis, raum: DesignRaum) -> Part:
    return _REGISTER[parameter.typ](parameter, raum)  # type: ignore[attr-defined]


# ---------------------------------------------------------------------------
UEBERLAPPUNG = 0.6  # mm, Designs greifen so weit in Nabe und Bett ein


def _ring(r_aussen: float, r_innen: float, hoehe: float) -> Part:
    unten = Align.MIN
    voll = Cylinder(r_aussen, hoehe, align=(Align.CENTER, Align.CENTER, unten))
    loch = Cylinder(r_innen, hoehe, align=(Align.CENTER, Align.CENTER, unten))
    return voll - loch


@design("speichen")
def _speichen(p: Speichen, raum: DesignRaum) -> Part:
    r0 = raum.r_nabe - UEBERLAPPUNG
    r1 = raum.r_bett_innen + UEBERLAPPUNG
    laenge = r1 - r0
    b_innen = p.breite
    b_aussen = p.breite_aussen or p.breite

    # Umfang an der Nabe begrenzt die Speichenbreite
    platz = 2 * math.pi * raum.r_nabe / p.anzahl
    if b_innen >= platz * 0.9:
        raise ValueError(
            f"{p.anzahl} Speichen à {b_innen} mm passen nicht um die Nabe "
            f"(max. ca. {platz * 0.9:.1f} mm)"
        )

    from build123d import BuildPart, BuildSketch, Plane, Polygon, extrude

    with BuildPart() as bp:
        with BuildSketch(Plane.XY):
            for i in range(p.anzahl):
                winkel = i * 360 / p.anzahl
                punkte = [
                    (r0, -b_innen / 2),
                    (r1, -b_aussen / 2),
                    (r1, b_aussen / 2),
                    (r0, b_innen / 2),
                ]
                c, s = math.cos(math.radians(winkel)), math.sin(math.radians(winkel))
                gedreht = [(x * c - y * s, x * s + y * c) for x, y in punkte]
                Polygon(*gedreht, align=None)
        extrude(amount=raum.tiefe)
    # Außen alles abschneiden, was über das Bett hinausragt
    return bp.part & Cylinder(
        raum.r_bett_innen + UEBERLAPPUNG, raum.tiefe, align=(Align.CENTER, Align.CENTER, Align.MIN)
    )


@design("lochscheibe")
def _lochscheibe(p: Lochscheibe, raum: DesignRaum) -> Part:
    scheibe = _ring(raum.r_bett_innen + UEBERLAPPUNG, raum.r_nabe - UEBERLAPPUNG, raum.tiefe)
    ringbreite = raum.r_bett_innen - raum.r_nabe
    teilkreis = raum.r_nabe + ringbreite / 2
    max_d_radial = ringbreite - 2 * raum.min_wand
    max_d_umfang = 2 * math.pi * teilkreis / p.anzahl - raum.min_wand
    d = p.loch_durchmesser or 0.8 * min(max_d_radial, max_d_umfang)
    if d > min(max_d_radial, max_d_umfang):
        raise ValueError(
            f"Löcher Ø{d} mm zu groß; maximal ca. {min(max_d_radial, max_d_umfang):.1f} mm"
        )
    for i in range(p.anzahl):
        w = math.radians(i * 360 / p.anzahl)
        loch = Pos(teilkreis * math.cos(w), teilkreis * math.sin(w), 0) * Cylinder(
            d / 2, raum.tiefe, align=(Align.CENTER, Align.CENTER, Align.MIN)
        )
        scheibe -= loch
    return scheibe


@design("vollscheibe")
def _vollscheibe(p: Vollscheibe, raum: DesignRaum) -> Part:
    return _ring(raum.r_bett_innen + UEBERLAPPUNG, raum.r_nabe - UEBERLAPPUNG, raum.tiefe)
