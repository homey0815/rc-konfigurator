"""Kalibrierkörper für ein Druckprofil.

Eine Platte mit zwei Reihen:
- oben: Sechskant-Taschen für den gewählten Mitnehmer mit steigender Zugabe,
- unten: Achsbohrungen mit steigender Zugabe.
Die Zugabe ist neben jedem Loch eingraviert.

Ablauf: drucken -> echten Mitnehmer und Achse probieren -> beste Werte in
profile/<id>.yaml eintragen -> status: kalibriert.
"""

from __future__ import annotations

import math

from build123d import Align, Box, Cylinder, Part, Pos, RegularPolygon, Text, extrude

from ..bibliothek import Druckprofil, Mitnehmer

STANDARD_STUFEN = (0.0, 0.1, 0.2, 0.3, 0.4)
SCHRIFT = 3.5
GRAVUR = 0.6


def erzeuge_toleranztest(
    mitnehmer: Mitnehmer,
    profil: Druckprofil,
    stufen: tuple[float, ...] = STANDARD_STUFEN,
) -> Part:
    dicke = max(mitnehmer.dicke, 3.0)
    ecke = mitnehmer.schluesselweite / math.cos(math.radians(30))
    teilung = ecke + 2 * profil.min_wandstaerke + 3.0
    zeile = teilung + SCHRIFT + 2
    breite = teilung * len(stufen) + 4
    tiefe = 2 * zeile + 4

    platte = Box(breite, tiefe, dicke, align=(Align.MIN, Align.MIN, Align.MIN))

    for i, zugabe in enumerate(stufen):
        x = 2 + teilung * (i + 0.5)
        y_hex = tiefe - 2 - teilung / 2
        y_bohr = y_hex - zeile

        sw = mitnehmer.schluesselweite + zugabe
        platte -= Pos(x, y_hex, -0.5) * extrude(
            RegularPolygon(sw / 2, 6, major_radius=False), amount=dicke + 1
        )
        d = mitnehmer.achse_durchmesser + zugabe
        platte -= Pos(x, y_bohr, -0.5) * Cylinder(
            d / 2, dicke + 1, align=(Align.CENTER, Align.CENTER, Align.MIN)
        )

        for y in (y_hex, y_bohr):
            beschriftung = extrude(Text(f"{zugabe:.2f}", SCHRIFT), amount=GRAVUR)
            platte -= Pos(x, y - teilung / 2 - 0.2, dicke - GRAVUR) * beschriftung

    return platte
