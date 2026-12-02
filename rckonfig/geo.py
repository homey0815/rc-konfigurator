"""Kleine Geometrie-Helfer, damit Generatoren in Fahrzeugkoordinaten lesbar bleiben.

Fahrzeugkoordinaten: X nach vorn, Y nach links, Z nach oben.
Ursprung: Mitte Radstand, Mitte Fahrzeug, auf dem Boden.
"""

from __future__ import annotations

import math

from build123d import Axis, Box, Cylinder, Location, Part, Plane, Pos, Rot, Vector, mirror


def quader(x0: float, x1: float, y0: float, y1: float, z0: float, z1: float) -> Part:
    x0, x1 = sorted((x0, x1))
    y0, y1 = sorted((y0, y1))
    z0, z1 = sorted((z0, z1))
    return Pos((x0 + x1) / 2, (y0 + y1) / 2, (z0 + z1) / 2) * Box(x1 - x0, y1 - y0, z1 - z0)


def zyl_z(x: float, y: float, z0: float, z1: float, r: float) -> Part:
    z0, z1 = sorted((z0, z1))
    return Pos(x, y, (z0 + z1) / 2) * Cylinder(r, z1 - z0)


def zyl_y(x: float, y0: float, y1: float, z: float, r: float) -> Part:
    y0, y1 = sorted((y0, y1))
    return Pos(x, (y0 + y1) / 2, z) * Rot(90, 0, 0) * Cylinder(r, y1 - y0)


def zyl_x(x0: float, x1: float, y: float, z: float, r: float) -> Part:
    x0, x1 = sorted((x0, x1))
    return Pos((x0 + x1) / 2, y, z) * Rot(0, 90, 0) * Cylinder(r, x1 - x0)


def stab(p1, p2, r: float) -> Part:
    """Zylinder zwischen zwei Punkten (Dämpfer, Gestänge, Wellen)."""
    a, b = Vector(*p1), Vector(*p2)
    d = b - a
    laenge = d.length
    mitte = (a + b) * 0.5
    return Location(Plane(origin=mitte, z_dir=d)) * Cylinder(r, laenge)


def abstand(p1, p2) -> float:
    return math.dist(p1, p2)


def spiegeln_y(teil: Part) -> Part:
    """Links/rechts spiegeln (an der XZ-Ebene)."""
    return mirror(teil, Plane.XZ)


def drehen_z180(teil: Part) -> Part:
    """Vorn links -> hinten rechts usw."""
    return teil.rotate(Axis.Z, 180)
