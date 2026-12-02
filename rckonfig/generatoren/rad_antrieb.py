"""Gedruckter TPU-Reifen und gedruckte Riemenscheibe.

Beide werden in Druckausrichtung erzeugt: Achse = Z, Unterseite bei z = 0.
"""

from __future__ import annotations

import math

from build123d import (
    Align,
    Axis,
    Cone,
    Cylinder,
    Part,
    Plane,
    Polygon,
    Pos,
    make_face,
    revolve,
)

UNTEN = (Align.CENTER, Align.CENTER, Align.MIN)


def tpu_reifen(
    *,
    innen_d: float,
    aussen_d: float,
    breite: float,
    profil: str = "rillen",
    rillen: int = 3,
    s: float = 1.0,
) -> Part:
    """Reifen als Rotationskörper mit abgerundeten Schultern und Umfangsrillen."""
    ri, ro = innen_d / 2, aussen_d / 2
    if ro - ri < 3 * s:
        raise ValueError(
            f"Gedruckter Reifen zu dünn: Außen Ø{aussen_d} / Innen Ø{innen_d} mm "
            f"(mindestens {6 * s:.1f} mm Durchmesserdifferenz)"
        )
    schulter = min(2.5 * s, (ro - ri) / 2, breite / 4)
    # Querschnitt (r, z) mit angefasten Schultern (45°, druckt ohne Stützen)
    punkte = [
        (ri, 0),
        (ro - schulter, 0),
        (ro, schulter),
        (ro, breite - schulter),
        (ro - schulter, breite),
        (ri, breite),
    ]
    reifen = revolve(make_face(Plane.XZ * Polygon(*punkte, align=None).wire()), Axis.Z)
    if profil == "rillen" and rillen > 0:
        rille_b = 1.2 * s
        tiefe = min(1.2 * s, (ro - ri) / 3)
        lauf = breite - 2 * schulter
        for i in range(rillen):
            z = schulter + lauf * (i + 1) / (rillen + 1)
            ring = Pos(0, 0, z - rille_b / 2) * (
                Cylinder(ro + 1, rille_b, align=UNTEN) - Cylinder(ro - tiefe, rille_b, align=UNTEN)
            )
            reifen -= ring
    return reifen


def riemenscheibe(
    *,
    zaehne: int,
    teilung: float,
    riemen_breite: float,
    bohrung: float,
    spuren: int = 1,
    s: float = 1.0,
) -> Part:
    """Zahnscheibe für S3M/HTD3/2GT-ähnliche Riemen, ein- oder zweispurig.

    Die Zahnform ist eine Näherung mit runden Lücken – für Druckteile genau genug.
    Unten ein Bord, zwischen den Spuren ein Bord, oben ein 45°-Bord (stützfrei),
    darüber eine Nabe mit Kernloch für eine Madenschraube.
    Spur 1 liegt mittig bei z = bord + spur_b/2, Spur 2 um spur_b + bord höher.
    """
    from build123d import Rot

    pld = 0.38 if teilung >= 3 else 0.254  # Abstand Teilkreis zu Außendurchmesser
    d_teil = zaehne * teilung / math.pi
    r_aussen = d_teil / 2 - pld
    tiefe = 0.38 * teilung
    r_luecke = 0.32 * teilung
    bord = 1.0 * s
    bord_h = 1.5 * s
    spur_b = riemen_breite + 1.0
    verzahnt_h = spuren * spur_b + (spuren - 1) * bord

    scheibe = Pos(0, 0, bord) * Cylinder(r_aussen, verzahnt_h, align=UNTEN)
    for i in range(zaehne):
        w = 2 * math.pi * i / zaehne
        rc = r_aussen - tiefe + r_luecke
        scheibe -= Pos(rc * math.cos(w), rc * math.sin(w), bord) * Cylinder(
            r_luecke, verzahnt_h, align=UNTEN
        )
    teil = scheibe + Cylinder(r_aussen + bord_h, bord, align=UNTEN)
    for k in range(1, spuren):
        teil += Pos(0, 0, bord + k * spur_b + (k - 1) * bord) * Cylinder(r_aussen + bord_h, bord, align=UNTEN)
    z_oben = bord + verzahnt_h
    teil += Pos(0, 0, z_oben) * Cone(r_aussen - tiefe, r_aussen + bord_h, bord_h, align=UNTEN)
    teil += Pos(0, 0, z_oben + bord_h) * Cylinder(r_aussen + bord_h, 0.6 * s, align=UNTEN)
    hoehe = z_oben + bord_h + 0.6 * s
    nabe_h = 4 * s
    teil += Pos(0, 0, hoehe) * Cylinder(bohrung / 2 + 3.5 * s, nabe_h, align=UNTEN)
    teil -= Cylinder(bohrung / 2, hoehe + nabe_h, align=UNTEN)
    teil -= Pos(0, 0, hoehe + nabe_h / 2) * Rot(0, 90, 0) * Cylinder(
        1.25 * s, bohrung + 8 * s, align=(Align.CENTER, Align.CENTER, Align.MIN)
    )
    return teil
