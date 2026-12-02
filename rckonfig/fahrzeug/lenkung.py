"""Lenkgeometrie: Lenkschieber → Spurstange → Lenkhebel am Achsschenkel.

Draufsicht (2D), vorn links als Referenz. Der Lenkschieber bewegt sich quer (Y).
Ackermann entsteht über den Winkel der Lenkhebel (Lenktrapez): zeigen die
Hebel genau auf die Hinterachsmitte, ergibt das annähernd 100 % Ackermann.

Vorzeichen: Lenkwinkel positiv = Linkskurve (gegen den Uhrzeigersinn von oben).
"""

from __future__ import annotations

import math
from dataclasses import dataclass


@dataclass(frozen=True)
class LenkGeometrie:
    x_k: float  # Achsschenkelstift vorn, X
    y_k: float  # Achsschenkelstift links, Y
    arm: tuple[float, float]  # Vektor Stift -> Kugelkopf Lenkhebel (vorn links)
    x_s: float  # X der Spurstangen-Innenpunkte (Schieber)
    y_s: float  # Y Spurstangen-Innenpunkt links bei Geradeaus
    radstand: float

    @property
    def spurstange(self) -> float:
        ax, ay = self.x_k + self.arm[0], self.y_k + self.arm[1]
        return math.hypot(ax - self.x_s, ay - self.y_s)


def _drehe(v, w):
    c, s = math.cos(w), math.sin(w)
    return (v[0] * c - v[1] * s, v[0] * s + v[1] * c)


def winkel_loesen(A: float, B: float, c: float) -> float | None:
    """Kleinste Lösung |w| von A·cos(w) + B·sin(w) = c, None wenn keine existiert."""
    r = math.hypot(A, B)
    if r < 1e-12 or abs(c) > r:
        return None
    phi = math.atan2(B, A)
    d = math.acos(max(-1.0, min(1.0, c / r)))
    kandidaten = []
    for w in (phi + d, phi - d):
        w = (w + math.pi) % (2 * math.pi) - math.pi
        kandidaten.append(w)
    return min(kandidaten, key=abs)


def _winkel_links(g: LenkGeometrie, u: float) -> float | None:
    """Lenkwinkel des linken Rads (rad) bei Schieberweg u, None wenn nicht erreichbar.

    |K + R(w)·a − O| = l  ⇔  A·cos w + B·sin w = (|a|² + |d|² − l²) / 2  mit d = O − K.
    """
    l = g.spurstange
    dx, dy = g.x_s - g.x_k, g.y_s + u - g.y_k
    ax, ay = g.arm
    A = ax * dx + ay * dy
    B = ax * dy - ay * dx
    c = (ax * ax + ay * ay + dx * dx + dy * dy - l * l) / 2
    w = winkel_loesen(A, B, c)
    if w is None or abs(w) > math.radians(80):
        return None
    return w


def lenkwinkel(g: LenkGeometrie, u: float) -> tuple[float, float] | None:
    """(links, rechts) in Grad bei Schieberweg u (+ = Schieber nach links)."""
    wl = _winkel_links(g, u)
    wr = _winkel_links(g, -u)  # rechte Seite ist das Spiegelbild
    if wl is None or wr is None:
        return None
    return math.degrees(wl), -math.degrees(wr)


def ackermann_ideal_aussen(innen_grad: float, spurweite_stifte: float, radstand: float) -> float:
    """Außenwinkel nach Ackermann für einen gegebenen Innenwinkel."""
    cot = 1 / math.tan(math.radians(innen_grad)) + spurweite_stifte / radstand
    return math.degrees(math.atan(1 / cot))


@dataclass
class LenkErgebnis:
    weg: float  # Schieberweg für den Soll-Einschlag (mm, je Seite)
    innen: float  # erreichter Einschlag innen (°)
    aussen: float  # zugehöriger Einschlag außen (°)
    ackermann: float  # % bei 20° Innenwinkel
    wendekreis: float  # m, Durchmesser über das kurvenäußere Vorderrad
    hinweise: list[str]


def auslegen(g: LenkGeometrie, einschlag_soll: float, max_weg: float) -> LenkErgebnis:
    """Schieberweg für den Soll-Einschlag suchen und Kennwerte berechnen."""
    hinweise: list[str] = []

    def innen_bei(u):
        r = lenkwinkel(g, u)
        return None if r is None else max(abs(r[0]), abs(r[1]))

    # Größten sinnvollen Weg suchen: bis die Spurstange durchschlägt oder der Winkel nicht mehr wächst
    u_lim, letzter, u = 0.0, 0.0, 0.0
    while u < max_weg:
        u = min(u + 0.1, max_weg)
        w = innen_bei(u)
        if w is None or w < letzter:
            break
        u_lim, letzter = u, w
    if letzter < einschlag_soll:
        weg = u_lim
        hinweise.append(
            f"Soll-Einschlag {einschlag_soll:.0f}° nicht erreichbar – maximal {letzter:.0f}° "
            "(Spurstange schlägt durch oder Schieberweg zu klein)"
        )
    else:
        lo, hi = 0.0, u_lim
        for _ in range(40):
            m = (lo + hi) / 2
            if innen_bei(m) < einschlag_soll:
                lo = m
            else:
                hi = m
        weg = (lo + hi) / 2
    wl, wr = lenkwinkel(g, weg)
    innen, aussen = max(abs(wl), abs(wr)), min(abs(wl), abs(wr))

    # Ackermann bei 20° innen
    u20 = None
    lo, hi = 0.0, weg
    if innen_bei(weg) >= 20:
        for _ in range(40):
            m = (lo + hi) / 2
            if innen_bei(m) < 20:
                lo = m
            else:
                hi = m
        u20 = (lo + hi) / 2
    ref_u = u20 if u20 is not None else weg
    a, b = lenkwinkel(g, ref_u)
    i_ref, o_ref = max(abs(a), abs(b)), min(abs(a), abs(b))
    o_ideal = ackermann_ideal_aussen(i_ref, 2 * g.y_k, g.radstand)
    ackermann = 100 * (i_ref - o_ref) / (i_ref - o_ideal) if i_ref - o_ideal > 1e-6 else 0.0

    # Wendekreis: kurvenäußeres Vorderrad, Radmitte etwa am Achsschenkelstift
    wendekreis = 2 * g.radstand / math.sin(math.radians(aussen)) / 1000 if aussen > 0.5 else float("inf")
    return LenkErgebnis(weg=weg, innen=innen, aussen=aussen, ackermann=ackermann,
                        wendekreis=wendekreis, hinweise=hinweise)


def geometrie_fuer_ackermann(
    *, x_k: float, y_k: float, x_s: float, y_s: float, radstand: float, soll_prozent: float,
    einschlag: float,
) -> tuple[LenkGeometrie, LenkErgebnis]:
    """Lenkhebelwinkel so wählen, dass der gewünschte Ackermann-Anteil (bei 20°) erreicht wird."""

    def baue(winkel):
        laenge = (x_k - x_s) / math.cos(winkel)
        g = LenkGeometrie(x_k=x_k, y_k=y_k, arm=(-laenge * math.cos(winkel), -laenge * math.sin(winkel)),
                          x_s=x_s, y_s=y_s, radstand=radstand)
        return g, auslegen(g, einschlag, max_weg=0.8 * (y_k - y_s))

    # Lenkhebel zeigt nie nach außen (sonst ragt er ins Rad): Winkel 0 … 35°
    lo, hi = 0.0, math.radians(35)
    g, e = baue(lo)
    if e.ackermann >= soll_prozent:
        if e.ackermann > soll_prozent + 5:
            e.hinweise.append(
                f"Ackermann {soll_prozent:.0f} % ist mit dieser Spur/Radstand nicht erreichbar – "
                f"Minimum ca. {e.ackermann:.0f} %"
            )
        return g, e
    for _ in range(30):
        m = (lo + hi) / 2
        g, e = baue(m)
        if e.ackermann < soll_prozent:
            lo = m
        else:
            hi = m
    return baue((lo + hi) / 2)
