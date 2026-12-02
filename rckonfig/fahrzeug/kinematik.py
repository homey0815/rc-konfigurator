"""Fahrwerkskinematik einer Ecke (vorn links; hinten ist baugleich).

Modell
------
- Querlenker dreht um seine innere Achse (parallel zu X) bei (y_i, z_l).
- Der Achsschenkel hängt unten am Querlenkerauge und oben an der Sturzstange,
  deren anderes Ende fest an der Dämpferbrücke sitzt. In der Frontansicht ist das
  ein Viergelenk; der Achsschenkel bewegt sich darin als starrer Körper.
- Die Spurstange hat feste Länge. Damit sie passt, muss sich der Achsschenkel um
  die Lenkachse (unteres Auge → oberer Kugelkopf) drehen: das ist der Bump-Steer.
- Der Dämpfer sitzt unten am Querlenker, oben fest an der Dämpferbrücke.

Vorzeichen: Einfedern = positiver Federweg. Negativer Sturz = Rad oben nach innen.
Vorspur positiv = Radvorderkante nach innen.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field

Vec = tuple[float, float, float]


def _sub(a, b):
    return (a[0] - b[0], a[1] - b[1], a[2] - b[2])


def _add(a, b):
    return (a[0] + b[0], a[1] + b[1], a[2] + b[2])


def _mul(a, k):
    return (a[0] * k, a[1] * k, a[2] * k)


def _dot(a, b):
    return a[0] * b[0] + a[1] * b[1] + a[2] * b[2]


def _cross(a, b):
    return (a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0])


def _norm(a):
    return math.sqrt(_dot(a, a))


def _dreh_achse(p: Vec, punkt: Vec, richtung: Vec, w: float) -> Vec:
    """Rodrigues: p um die Achse (punkt, richtung) um w drehen."""
    k = _mul(richtung, 1 / _norm(richtung))
    v = _sub(p, punkt)
    c, s = math.cos(w), math.sin(w)
    r = _add(_add(_mul(v, c), _mul(_cross(k, v), s)), _mul(k, _dot(k, v) * (1 - c)))
    return _add(punkt, r)


def _dreh_x(p: Vec, um: Vec, w: float) -> Vec:
    """Drehung um eine Achse parallel zu X durch 'um' (Frontansicht)."""
    y, z = p[1] - um[1], p[2] - um[2]
    c, s = math.cos(w), math.sin(w)
    return (p[0], um[1] + y * c - z * s, um[2] + y * s + z * c)


def _kreisschnitt(c1, r1, c2, r2):
    """Schnittpunkte zweier Kreise in der YZ-Ebene; der obere zuerst."""
    dy, dz = c2[0] - c1[0], c2[1] - c1[1]
    d = math.hypot(dy, dz)
    if d > r1 + r2 or d < abs(r1 - r2) or d == 0:
        return None
    a = (r1 * r1 - r2 * r2 + d * d) / (2 * d)
    h = math.sqrt(max(r1 * r1 - a * a, 0))
    my, mz = c1[0] + a * dy / d, c1[1] + a * dz / d
    p1 = (my - h * dz / d, mz + h * dy / d)
    p2 = (my + h * dz / d, mz - h * dy / d)
    return sorted((p1, p2), key=lambda p: -p[1])


@dataclass(frozen=True)
class Ecke:
    """Alle Gelenkpunkte einer Ecke in Konstruktionslage (Fahrzeugkoordinaten)."""

    lenker_innen: Vec  # Querlenker-Drehachse (Punkt)
    lenker_aussen: Vec  # unteres Achsschenkelauge
    sturz_oben_ks: Vec  # Kugelkopf Sturzstange am Achsschenkel
    sturz_oben_turm: Vec  # Kugelkopf Sturzstange an der Dämpferbrücke
    radmitte: Vec
    lenkhebel: Vec  # Kugelkopf Spurstange am Achsschenkel
    spurstange_innen: Vec  # Kugelkopf Spurstange am Schieber
    daempfer_unten: Vec  # am Querlenker
    daempfer_oben: Vec  # an der Dämpferbrücke
    daempfer_min: float  # kürzeste Länge (eingefedert)
    daempfer_max: float  # längste Länge (ausgefedert)
    bodenfreiheit: float


@dataclass
class Punkt:
    federweg: float
    sturz: float
    vorspur: float
    daempfer: float
    spur_aenderung: float


@dataclass
class KinematikErgebnis:
    kurve: list[Punkt]  # im nutzbaren Bereich
    ein: float  # möglicher Federweg einfedern bis Dämpferanschlag (mm, am Rad)
    aus: float  # ausfedern bis Dämpferanschlag (mm, positiv)
    ein_nutz: float  # nutzbar: bis die Platte aufsetzt
    aus_nutz: float  # empfohlene Ausfederbegrenzung
    uebersetzung: float  # Dämpferweg / Radweg in Konstruktionslage
    sturz_pro_mm: float  # °/mm beim Einfedern
    bump_steer_pro_mm: float  # ° Vorspur je mm
    bump_steer_max: float  # größte Vorspuränderung über den Federweg (°)
    sturz_je_mm_stange: float  # ° Sturz je mm Längenänderung der Sturzstange
    aufsetzen_bei: float | None  # Einfederweg, bei dem die Platte den Boden berührt
    hinweise: list[str] = field(default_factory=list)


def _lage(e: Ecke, theta: float, sturz_turm: Vec | None = None, sturz_laenge: float | None = None,
          lenk_z: float = 0.0, spur_z: float = 0.0, lenkung: bool = True):
    """Lage aller Achsschenkelpunkte bei Querlenkerwinkel theta. None, wenn geometrisch unmöglich."""
    turm = sturz_turm or e.sturz_oben_turm
    p_o = _dreh_x(e.lenker_aussen, e.lenker_innen, theta)
    d_k = math.hypot(e.sturz_oben_ks[1] - e.lenker_aussen[1], e.sturz_oben_ks[2] - e.lenker_aussen[2])
    l_c = sturz_laenge if sturz_laenge is not None else math.hypot(
        e.sturz_oben_ks[1] - turm[1], e.sturz_oben_ks[2] - turm[2])
    loesung = _kreisschnitt((p_o[1], p_o[2]), d_k, (turm[1], turm[2]), l_c)
    if loesung is None:
        return None
    uy, uz = loesung[0]
    # Drehwinkel des Achsschenkels in der Frontansicht
    w0 = math.atan2(e.sturz_oben_ks[2] - e.lenker_aussen[2], e.sturz_oben_ks[1] - e.lenker_aussen[1])
    w1 = math.atan2(uz - p_o[2], uy - p_o[1])
    phi = w1 - w0

    def mit(p):
        q = _dreh_x(p, e.lenker_aussen, phi)
        return _add(q, _sub(p_o, e.lenker_aussen))

    u_k = (e.sturz_oben_ks[0], uy, uz)
    rad = mit(e.radmitte)
    dmp_u = _dreh_x(e.daempfer_unten, e.lenker_innen, theta)
    daempfer = _norm(_sub(e.daempfer_oben, dmp_u))
    if not lenkung:
        return {"federweg": rad[2] - e.radmitte[2], "sturz": -math.degrees(phi), "vorspur": 0.0,
                "daempfer": daempfer, "spur": rad[1] - e.radmitte[1], "phi": phi}
    hebel = mit(_add(e.lenkhebel, (0, 0, lenk_z)))
    # Lenkdrehung um die Lenkachse, bis die Spurstange wieder passt
    innen = _add(e.spurstange_innen, (0, 0, spur_z))
    l_t = _norm(_sub(_add(e.lenkhebel, (0, 0, lenk_z)), innen))
    achse = _sub(u_k, p_o)

    # Geschlossene Lösung: Drehung um die Lenkachse, bis der Abstand zur Spurstange passt
    from .lenkung import winkel_loesen

    k = _mul(achse, 1 / _norm(achse))
    v = _sub(hebel, p_o)
    v_par = _mul(k, _dot(k, v))
    v_perp = _sub(v, v_par)
    kxv = _cross(k, v)
    w = _sub(_add(p_o, v_par), innen)
    A, B = _dot(w, v_perp), _dot(w, kxv)
    c = (l_t * l_t - _dot(w, w) - _dot(v_perp, v_perp)) / 2
    delta = winkel_loesen(A, B, c)
    if delta is None or abs(delta) > math.radians(20):
        return None
    # Vorspur aus der Fahrtrichtung des Rads: linkes Rad, Vorderkante nach innen (−y) = Vorspur
    vorn = _dreh_achse(mit(_add(e.radmitte, (10.0, 0, 0))), p_o, achse, delta)
    mitte = _dreh_achse(rad, p_o, achse, delta)
    richtung = _sub(vorn, mitte)
    vorspur = -math.degrees(math.atan2(richtung[1], richtung[0]))
    return {
        "federweg": rad[2] - e.radmitte[2],
        "sturz": -math.degrees(phi),
        "vorspur": vorspur,
        "daempfer": daempfer,
        "spur": rad[1] - e.radmitte[1],
        "phi": phi,
    }


def _bump_steer(e: Ecke, thetas, lenk_z=0.0, spur_z=0.0) -> float:
    werte = [_lage(e, t, lenk_z=lenk_z, spur_z=spur_z) for t in thetas]
    werte = [w["vorspur"] for w in werte if w]
    return max(abs(w) for w in werte) if werte else float("inf")


def federweg_grenzen(e: Ecke) -> tuple[float, float, list[float]]:
    """(ein, aus, Querlenkerwinkel) bis zu den Dämpferanschlägen, ohne Lenkung gerechnet."""
    wege, winkel = [], []
    schritt = math.radians(0.25)
    for k in range(-120, 121):
        lage = _lage(e, k * schritt, lenkung=False)
        if lage and e.daempfer_min - 1e-6 <= lage["daempfer"] <= e.daempfer_max + 1e-6:
            wege.append(lage["federweg"])
            winkel.append(k * schritt)
    if not wege:
        raise ValueError("Fahrwerk geometrisch nicht beweglich")
    return max(wege), -min(wege), winkel


def nutzbereich(e: Ecke) -> tuple[float, float]:
    ein, aus, _ = federweg_grenzen(e)
    ein_nutz = min(ein, e.bodenfreiheit)
    return ein_nutz, min(aus, max(ein_nutz, 4.0))


def winkel_fuer(e: Ecke, ein: float, aus: float, anzahl: int = 13) -> list[float]:
    """Querlenkerwinkel, die den Federweg −aus … +ein gleichmäßig abdecken."""
    def theta_bei(h):
        lo, hi = math.radians(-30), math.radians(30)
        for _ in range(40):
            m = (lo + hi) / 2
            lage = _lage(e, m, lenkung=False)
            if lage is None or lage["federweg"] < h:
                lo = m
            else:
                hi = m
        return (lo + hi) / 2
    return [theta_bei(-aus + (ein + aus) * i / (anzahl - 1)) for i in range(anzahl)]


def bump_steer_max(e: Ecke, thetas: list[float], lenk_z: float = 0.0, spur_z: float = 0.0) -> float:
    return _bump_steer(e, thetas, lenk_z, spur_z)


def analysiere(e: Ecke) -> KinematikErgebnis:
    hinweise: list[str] = []
    ein, aus, _ = federweg_grenzen(e)
    ein_nutz, aus_nutz = nutzbereich(e)
    kurve: list[Punkt] = []
    for th in winkel_fuer(e, ein_nutz, aus_nutz, 25):
        lage = _lage(e, th)
        if lage:
            kurve.append(Punkt(lage["federweg"], lage["sturz"], lage["vorspur"], lage["daempfer"], lage["spur"]))
    if not kurve:
        raise ValueError("Fahrwerk geometrisch nicht beweglich (Spurstange passt nicht)")

    # Ableitungen in Konstruktionslage
    d = math.radians(0.5)
    a, b = _lage(e, -d), _lage(e, d)
    dh = b["federweg"] - a["federweg"]
    uebersetzung = abs((b["daempfer"] - a["daempfer"]) / dh)
    sturz_pro_mm = (b["sturz"] - a["sturz"]) / dh
    bump_pro_mm = (b["vorspur"] - a["vorspur"]) / dh
    bump_max = max(abs(p.vorspur) for p in kurve)

    # Sturz-Einstellung über die Länge der Sturzstange
    l0 = math.hypot(e.sturz_oben_ks[1] - e.sturz_oben_turm[1], e.sturz_oben_ks[2] - e.sturz_oben_turm[2])
    plus = _lage(e, 0.0, sturz_laenge=l0 + 0.5, lenkung=False)
    minus = _lage(e, 0.0, sturz_laenge=l0 - 0.5, lenkung=False)
    sturz_je_mm = (plus["sturz"] - minus["sturz"]) if plus and minus else 0.0

    aufsetzen = e.bodenfreiheit if e.bodenfreiheit < ein else None
    if aus > aus_nutz + 0.5:
        hinweise.append(
            f"Ausfedern mit Droop-Schrauben auf ca. {aus_nutz:.1f} mm begrenzen "
            f"(Dämpfer erlaubt {aus:.1f} mm) – sonst werden Sturz- und Spuränderung groß"
        )
    if uebersetzung < 0.45:
        hinweise.append(
            f"Dämpferübersetzung {uebersetzung:.2f} (üblich 0,5–0,7): weichere Federn und dünneres Dämpferöl "
            "verwenden, etwa Faktor {:.1f} weicher als für Standard-Chassis".format((0.6 / uebersetzung) ** 2)
        )
    return KinematikErgebnis(kurve=kurve, ein=ein, aus=aus, ein_nutz=ein_nutz, aus_nutz=aus_nutz,
                             uebersetzung=uebersetzung,
                             sturz_pro_mm=sturz_pro_mm, bump_steer_pro_mm=bump_pro_mm,
                             bump_steer_max=bump_max, sturz_je_mm_stange=sturz_je_mm,
                             aufsetzen_bei=aufsetzen, hinweise=hinweise)


def sturz_bei(e: Ecke, turm: Vec, federweg: float) -> float | None:
    """Sturz bei gegebenem Einfederweg mit anderem Anlenkpunkt an der Dämpferbrücke.

    Die Sturzstange wird dabei auf 0° Sturz in Konstruktionslage eingestellt.
    """
    l_c = math.hypot(e.sturz_oben_ks[1] - turm[1], e.sturz_oben_ks[2] - turm[2])
    lo, hi = math.radians(-25), math.radians(25)
    for _ in range(60):
        m = (lo + hi) / 2
        lage = _lage(e, m, sturz_turm=turm, sturz_laenge=l_c, lenkung=False)
        if lage is None:
            return None
        if lage["federweg"] < federweg:
            lo = m
        else:
            hi = m
    lage = _lage(e, (lo + hi) / 2, sturz_turm=turm, sturz_laenge=l_c, lenkung=False)
    return lage["sturz"] if lage else None
