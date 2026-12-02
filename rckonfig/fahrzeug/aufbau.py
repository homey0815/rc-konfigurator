"""Baut aus einer Fahrzeug-Konfiguration das komplette Ergebnis:
Druckteile (mit Druckausrichtung), Kaufteil- und Normteilliste, Vorschaukörper,
Kennwerte und Prüfhinweise.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field
from typing import Callable

from build123d import Axis, Location, Part, Pos, Rot

from ..bibliothek import Bibliothek
from ..bibliothek.modelle import ROLLEN_NAMEN
from ..generatoren.felge import FelgenKonfig, erzeuge_felge_werte
from ..generatoren.rad_antrieb import riemenscheibe, tpu_reifen
from ..geo import abstand, drehen_z180, quader, spiegeln_y, stab, zyl_y, zyl_z
from . import teile as T
from .konfig import Aufgeloest, FahrzeugKonfig, KonfigFehler, aufloesen
from .druckempfehlung import Druckempfehlung, empfehlung
from .layout import Layout, berechne_layout, riemenlaenge

NORMLAENGEN = (4, 5, 6, 8, 10, 12, 14, 16, 18, 20, 25, 30, 35, 40)

FARBEN = {
    "chassis": "#d9822b",
    "bulkheads": "#c0392b",
    "querlenker": "#2e86c1",
    "achsschenkel": "#8e44ad",
    "daempferbruecken": "#16a085",
    "getriebe": "#b9770e",
    "halter": "#7d8c2a",
    "karosseriehalter": "#5d6d7e",
    "felgen": "#e5e7e9",
    "reifen": "#2c2c2c",
    "riemenscheibe": "#f4d03f",
    "lenkung": "#1f9e89",
    "kauf": "#7f8c8d",
    "kauf_dunkel": "#3d4448",
    "kauf_hell": "#aab7b8",
}


@dataclass
class Druckteil:
    id: str
    name: str
    baugruppe: str
    druck: Part  # in Druckausrichtung, auf z = 0
    instanzen: list[Part]  # in Fahrzeugkoordinaten
    gewicht_g: float = 0.0
    bett_ok: bool = True
    masse: tuple[float, float, float] = (0, 0, 0)
    empfehlung: Druckempfehlung | None = None

    @property
    def menge(self) -> int:
        return len(self.instanzen)


@dataclass
class Kaufposition:
    gruppe: str  # "Kaufteil" | "Normteil"
    bezeichnung: str
    menge: int
    teil_id: str | None = None
    quelle: str | None = None
    hinweis: str = ""
    link: str | None = None


@dataclass
class Vorschaukoerper:
    id: str
    name: str
    art: str  # "druck" | "kauf"
    baugruppe: str
    farbe: str
    koerper: Part


@dataclass
class Ergebnis:
    konfig: FahrzeugKonfig
    aufgeloest: Aufgeloest
    layout: Layout
    druckteile: list[Druckteil]
    kaufliste: list[Kaufposition]
    vorschau: list[Vorschaukoerper]
    kennwerte: dict[str, str | float]
    hinweise: list[str] = field(default_factory=list)


# --------------------------------------------------------------------- Helfer
def _normieren(teil: Part) -> Part:
    bb = teil.bounding_box()
    return teil.moved(Location((-(bb.min.X + bb.max.X) / 2, -(bb.min.Y + bb.max.Y) / 2, -bb.min.Z)))


def _vier(ref: Part) -> list[Part]:
    """vorn links, vorn rechts, hinten links, hinten rechts"""
    fr = spiegeln_y(ref)
    return [ref, fr, drehen_z180(fr), drehen_z180(ref)]


def _punkte_vier(pkt: list[tuple[float, float]]) -> list[tuple[float, float]]:
    out = []
    for x, y in pkt:
        out += [(x, y), (x, -y), (-x, y), (-x, -y)]
    return out


def _normlaenge(mindest: float) -> int:
    for n in NORMLAENGEN:
        if n >= mindest - 0.01:
            return n
    return int(math.ceil(mindest))


def _rad_lage(L: Layout, x: float, links: bool, versatz_aussen: float) -> Location:
    """Platziert ein in Druckausrichtung erzeugtes Radteil (Achse Z, Außenseite z = 0)."""
    y_aussen = L.spur / 2 + L.radbreite / 2 - versatz_aussen
    if links:
        return Pos(x, y_aussen, L.z_a) * Rot(90, 0, 0)
    return Pos(x, -y_aussen, L.z_a) * Rot(-90, 0, 0)


# --------------------------------------------------------------------- Aufbau
def baue_fahrzeug(konfig: FahrzeugKonfig, bib: Bibliothek) -> Ergebnis:
    a = aufloesen(konfig, bib)
    L = berechne_layout(a)
    s = L.s
    t = a.teile
    hinweise = list(a.hinweise) + list(L.hinweise)
    profil = a.profil
    druck: list[Druckteil] = []
    plattenloecher: list[tuple[float, float]] = []

    def neu(id_, name, bg, ref_druck: Part, instanzen: list[Part], dreh: Callable[[Part], Part] | None = None):
        d = _normieren(dreh(ref_druck) if dreh else ref_druck)
        druck.append(Druckteil(id=id_, name=name, baugruppe=bg, druck=d, instanzen=instanzen))

    liegend_y = lambda p: p.rotate(Axis.X, 90)  # noqa: E731  Y-Achse wird senkrecht
    liegend_x = lambda p: p.rotate(Axis.Y, 90)  # noqa: E731

    # ---------------------------------------------------------- Fahrwerk
    wange, loecher = T.bulkhead_wange(L)
    neu("bulkhead-wange", "Bulkhead-Wange", "bulkheads", wange, _vier(wange), liegend_y)
    plattenloecher += _punkte_vier(loecher)

    bruecke = T.bulkhead_bruecke(L)
    neu("bulkhead-bruecke", "Bulkhead-Brücke", "bulkheads", bruecke, [bruecke, drehen_z180(bruecke)])

    turm = T.daempferbruecke(L)
    neu("daempferbruecke", "Dämpferbrücke", "daempferbruecken", turm, [turm, drehen_z180(turm)])

    arm = T.querlenker(L)
    arm_b = spiegeln_y(arm)
    neu("querlenker-a", "Querlenker A (vorn links / hinten rechts)", "querlenker", arm,
        [arm, drehen_z180(arm)])
    neu("querlenker-b", "Querlenker B (vorn rechts / hinten links)", "querlenker", arm_b,
        [arm_b, drehen_z180(arm_b)])

    ks = T.achsschenkel(L)
    ks_b = spiegeln_y(ks)
    neu("achsschenkel-a", "Achsschenkel A (vorn links / hinten rechts)", "achsschenkel", ks,
        [ks, drehen_z180(ks)], liegend_y)
    neu("achsschenkel-b", "Achsschenkel B (vorn rechts / hinten links)", "achsschenkel", ks_b,
        [ks_b, drehen_z180(ks_b)], liegend_y)

    # ---------------------------------------------------------- Antrieb
    bock, loecher = T.mittelwellenbock(L)
    neu("mittelwellenbock", "Mittelwellenbock", "getriebe", bock, [bock], liegend_y)
    plattenloecher += loecher
    traeger, loecher = T.getriebetraeger(L)
    neu("getriebetraeger", "Getriebeträger (Motor + Mittelwelle)", "getriebe", traeger, [traeger], liegend_y)
    plattenloecher += loecher

    if a.vorn_angetrieben:
        sp, loecher = T.spannrollenhalter(L)
        neu("spannrollenhalter", "Spannrollenhalter (vorderer Riemen)", "getriebe", sp, [sp], liegend_y)
        plattenloecher += loecher

    if L.rs_gedruckt:
        spuren = 2 if a.vorn_angetrieben else 1
        rs = riemenscheibe(zaehne=L.z_lp, teilung=L.pt, riemen_breite=L.riemen.breite,
                           bohrung=L.mwl.innen + profil.spiel_bohrung, spuren=spuren, s=s)
        lage = Pos(L.x_m, L.rs_y0, L.z_m) * Rot(-90, 0, 0)
        name = f"Riemenscheibe Mittelwelle {L.z_lp} Z" + (" (zweispurig)" if spuren == 2 else "")
        neu("riemenscheibe", name, "riemenscheibe", rs, [lage * rs])

    # ---------------------------------------------------------- Halter
    xa = L.sv_xc - L.servo.laschen_lochabstand / 2
    xb = L.sv_xc + L.servo.laschen_lochabstand / 2
    p1, l1 = T.servopfosten(L, xa)
    p2, l2 = T.servopfosten(L, xb)
    neu("servopfosten", "Servopfosten", "halter", p1, [p1, p2])
    plattenloecher += l1 + l2

    h1, l1 = T.akkuhalter(L, L.ak_x1, L.ak_x1 + L.ah_t)
    h2, l2 = T.akkuhalter(L, L.ak_x0 - L.ah_t, L.ak_x0)
    neu("akkuhalter", "Akkuhalter", "halter", h1, [h1, h2])
    plattenloecher += l1 + l2

    # ---------------------------------------------------------- Lenkung
    fuehrung, loecher = T.lenkfuehrung(L)
    neu("lenkfuehrung", "Lenkführung (vorn lenkend, hinten fixiert)", "lenkung", fuehrung,
        [fuehrung, drehen_z180(fuehrung)])
    plattenloecher += [(x, y) for x, y in loecher] + [(-x, -y) for x, y in loecher]
    schieber = T.lenkschieber(L)
    neu("lenkschieber", "Lenkschieber", "lenkung", schieber, [schieber, drehen_z180(schieber)])

    if a.bezug["karosseriehalter"] == "drucken":
        if L.karosserie_h > L.z_turm_top + 5 * s:
            kp = T.karosseriepfosten(L)
            kp_r = spiegeln_y(kp)
            neu("karosseriepfosten", "Karosseriepfosten", "karosseriehalter", kp,
                [kp, kp_r, drehen_z180(kp), drehen_z180(kp_r)], liegend_x)
        else:
            hinweise.append(
                "Karosseriehalter entfallen: die Dämpferbrücken reichen schon bis zur Karosseriehöhe"
            )

    # ---------------------------------------------------------- Räder
    horn_b = 1.2 * s
    rad_x = (L.x_v, L.x_v, L.x_h, L.x_h)
    rad_links = (True, False, True, False)
    if a.bezug["felgen"] == "drucken":
        fk = FelgenKonfig(
            name="felge", reifen="-", mitnehmer="-", druckprofil="-",
            einpresstiefe=L.et, design=konfig.felge.design,
            bett_wand=max(1.6 * s, profil.min_wandstaerke), horn_hoehe=1.2 * s, horn_breite=horn_b,
            design_tiefe=4 * s, nabe_wand=1.6 * s, klemmwand=2.5 * s,
        )
        try:
            fe = erzeuge_felge_werte(
                fk, sitz_d=L.sitz_d, breite=L.radbreite, mitnehmer=L.mw, profil=profil,
                aufziehen="reifen" in t and t["reifen"].befestigung == "aufziehen",
            )
        except ValueError as e:
            raise KonfigFehler([f"Felge: {e}"]) from None
        hinweise += [h for h in fe.hinweise if "kalibriert" not in h]
        neu("felge", "Felge", "felgen", fe.teil,
            [_rad_lage(L, x, li, 0) * fe.teil for x, li in zip(rad_x, rad_links)])

    if a.bezug["reifen"] == "drucken":
        breite = L.radbreite - 2 * horn_b - 0.4
        try:
            rf = tpu_reifen(innen_d=L.sitz_d - 0.4, aussen_d=L.rad_d, breite=breite,
                            profil=konfig.reifen.profil, rillen=konfig.reifen.rillen, s=s)
        except ValueError as e:
            raise KonfigFehler([str(e)]) from None
        neu("reifen-tpu", "Reifen (TPU)", "reifen", rf,
            [_rad_lage(L, x, li, horn_b + 0.2) * rf for x, li in zip(rad_x, rad_links)])

    # ---------------------------------------------------------- Chassisplatte
    bett = max(profil.bauraum[0], profil.bauraum[1])
    for id_, name, teil, umdrehen in T.chassisplatte(L, plattenloecher, bett):
        neu(id_, name, "chassis", teil, [teil], (lambda p: p.rotate(Axis.X, 180)) if umdrehen else None)

    # ---------------------------------------------------------- Gewicht, Druckbett
    for d in druck:
        bb = d.druck.bounding_box()
        d.masse = (round(bb.size.X, 1), round(bb.size.Y, 1), round(bb.size.Z, 1))
        bx, by, bz = profil.bauraum
        passt_flach = (bb.size.X <= bx and bb.size.Y <= by) or (bb.size.X <= by and bb.size.Y <= bx)
        d.bett_ok = passt_flach and bb.size.Z <= bz
        if not d.bett_ok:
            hinweise.append(f"{d.name} ({d.masse[0]}×{d.masse[1]}×{d.masse[2]} mm) passt nicht aufs Druckbett")
        d.empfehlung = empfehlung(d.id, profil.material)
        fuell = 1.0 if d.baugruppe == "reifen" else max(profil.fuellgrad, d.empfehlung.fuellung / 100)
        dichte = 1.21 if d.baugruppe == "reifen" else profil.dichte  # TPU
        d.gewicht_g = round(d.druck.volume / 1000 * dichte * fuell, 1)

    # ---------------------------------------------------------- Kaufteile als Körper
    vorschau: list[Vorschaukoerper] = []
    pruefkoerper: list[tuple[str, Part, set[str]]] = []

    def kauf(id_, name, koerper, farbe=FARBEN["kauf"], pruefen=True, ausnahmen=()):
        vorschau.append(Vorschaukoerper(id_, name, "kauf", "kauf", farbe, koerper))
        if pruefen:
            pruefkoerper.append((name, koerper, set(ausnahmen)))

    def kasten(x0, x1, y0, y1, z0, z1):
        return quader(x0, x1, y0, y1, z0, z1)

    # Akku, Servo
    ak = L.akku
    kauf("akku", f"Akku {ak.name}", kasten(L.ak_x0, L.ak_x1, L.ak_y0, L.ak_y1, L.z1, L.z1 + ak.hoehe),
         FARBEN["kauf_dunkel"], ausnahmen={"akkuhalter"})
    sv = L.servo
    sv_k = kasten(L.sv_xc - sv.laenge / 2, L.sv_xc + sv.laenge / 2, L.sv_y0, L.sv_y1, L.sv_z0, L.sv_z0 + sv.hoehe)
    lx = sv.laschen_lochabstand / 2 + 4 * s
    sv_k += kasten(L.sv_xc - lx, L.sv_xc + lx, L.sv_y0, L.sv_y1, L.sv_z0 + sv.laschen_hoehe,
                   L.sv_z0 + sv.laschen_hoehe + 2.5 * s)
    ax, ay, az = L.sv_abtrieb
    sv_k += zyl_z(ax, ay, L.sv_z0 + sv.hoehe, az, 2.5 * s)
    kauf("servo", f"Servo {sv.name}", sv_k, ausnahmen={"servopfosten"})

    # Elektronik: Regler und Empfänger links vor der Mittelwelle, sonst auf dem Akku
    rg, em = t["regler"], t["empfaenger"]
    elektronik = []
    x = L.el_x0
    x_akku = L.ak_x1 - 2 * s  # Ablage auf dem Akku, von vorn nach hinten
    for teil_, name in ((rg, "regler"), (em, "empfaenger")):
        for lx_, by_ in ((teil_.laenge, teil_.breite), (teil_.breite, teil_.laenge)):
            if x + lx_ <= L.el_x1 and L.el_y0 + by_ <= L.el_ymax:
                elektronik.append((name, teil_, kasten(x, x + lx_, L.el_y0, L.el_y0 + by_, L.z1, L.z1 + teil_.hoehe)))
                x += lx_ + 3 * s
                break
        else:
            z0 = L.z1 + ak.hoehe + 1
            y0 = (L.ak_y0 + L.ak_y1) / 2 - teil_.breite / 2
            elektronik.append((name, teil_, kasten(x_akku - teil_.laenge, x_akku,
                                                    y0, y0 + teil_.breite, z0, z0 + teil_.hoehe)))
            x_akku -= teil_.laenge + 3 * s
            hinweise.append(f"{teil_.name}: kein Platz neben dem Antrieb, liegt auf dem Akku (Klettband)")
    for name, teil_, k in elektronik:
        kauf(name, teil_.name, k, FARBEN["kauf_dunkel"] if name == "regler" else FARBEN["kauf_hell"])

    # Motor, Zahnräder, Mittelwelle
    mo = L.motor
    motor_k = zyl_y(L.x_mot, L.y_f, L.y_f + mo.laenge, L.z_m, L.r_mot)
    kauf("motor", f"Motor {mo.name}", motor_k, FARBEN["kauf_dunkel"], ausnahmen={"getriebetraeger"})
    kauf("ritzel", "Ritzel", zyl_y(L.x_mot, L.y_sp - L.rz.breite / 2, L.y_sp + L.rz.breite / 2, L.z_m, L.r_ritzel),
         FARBEN["kauf_hell"], pruefen=False)
    kauf("hauptzahnrad", "Hauptzahnrad",
         zyl_y(L.x_m, L.y_sp - L.hz.breite / 2, L.y_sp + L.hz.breite / 2, L.z_m, L.r_spur),
         FARBEN["kauf_hell"], ausnahmen={"mittelwellenbock", "getriebetraeger"})
    welle_y0 = (L.rs_y0 if L.rs_gedruckt else L.y_r - L.wp / 2) - 1
    welle_l = L.gt_y1 + 1 - welle_y0
    kauf("mittelwelle", "Mittelwelle", zyl_y(L.x_m, welle_y0, L.gt_y1 + 1, L.z_m, L.mwl.innen / 2),
         FARBEN["kauf_hell"], pruefen=False)
    if not L.rs_gedruckt:
        for i, y in enumerate([L.y_r] + ([L.y_r2] if L.y_r2 is not None else [])):
            kauf(f"riemenscheibe-{i}", "Riemenscheibe Mittelwelle",
                 zyl_y(L.x_m, y - L.wp / 2, y + L.wp / 2, L.z_m, L.d_lp / 2 + 1), FARBEN["kauf_hell"],
                 pruefen=False)

    # Differentiale, Antriebswellen, Riemen
    achsen = [("hinten", L.x_h, L.y_r)] + ([("vorn", L.x_v, L.y_r)] if a.vorn_angetrieben else [])
    for name, x_d, y_rs in achsen:
        kauf(f"diff-{name}", f"Differential {name}",
             zyl_y(x_d, -L.diff.breite / 2, L.diff.breite / 2, L.z_a, L.diff.koerper_d / 2),
             FARBEN["kauf_hell"], ausnahmen={"bulkhead-wange"})
        for sy in (1, -1):
            kauf(f"welle-{name}-{sy}", "Antriebswelle",
                 stab((x_d, sy * L.diff.breite / 2, L.z_a), (x_d, sy * (L.y_k_in + 1), L.z_a), 3 * s),
                 FARBEN["kauf_hell"], pruefen=False)
    riemen_r = 0.7 * s
    for name, x_d, y_rs, y_ms in [("hinten", L.x_h, L.y_r, L.y_r)] + (
        [("vorn", L.x_v, L.y_r, L.y_r2)] if a.vorn_angetrieben else []
    ):
        for sz in (1, -1):
            p0 = (x_d, y_rs, L.z_a + sz * L.d_diff / 2)
            p1 = (L.x_m, y_ms, L.z_m + sz * L.d_lp / 2)
            if name == "vorn" and sz == 1 and L.sp_h > 0.05:
                pm = (L.sp_x, L.sp_y, L.sp_z - L.sp_r - L.riemen_t / 2)
                k = stab(p0, pm, riemen_r) + stab(pm, p1, riemen_r)
            else:
                k = stab(p0, p1, riemen_r)
            kauf(f"riemen-{name}-{sz}", f"Riemen {name}", k, "#1b1b1b",
                 ausnahmen={"riemenscheibe", "bulkhead-wange"})
    if a.vorn_angetrieben:
        kauf("spannrolle", "Spannrolle (2 Kugellager)",
             zyl_y(L.sp_x, L.sp_y - L.sp_b / 2, L.sp_y + L.sp_b / 2, L.sp_z, L.sp_r), FARBEN["kauf_hell"],
             ausnahmen={"spannrollenhalter"})

    # Dämpfer
    d = L.daempfer
    for i, (x_b, sx) in enumerate(((L.x_v, 1), (L.x_h, -1))):
        for sy in (1, -1):
            xs = x_b + sx * L.x_s_off
            k = stab((xs, sy * L.y_s, L.z_ls), (xs, sy * L.y_s, L.z_sh), d.koerper_d / 2)
            kauf(f"daempfer-{i}-{sy}", "Stoßdämpfer", k, "#c9a227",
                 ausnahmen={"querlenker-a", "querlenker-b", "daempferbruecke"})

    # Gestänge (nur Vorschau und Längen für die Stückliste)
    gestaenge: list[tuple[str, float]] = []
    z_kugel = L.z_kugel
    hx, hy = L.lenkhebel
    for sy in (1, -1):
        for sx in (1, -1):
            oben = (sx * L.x_v, sy * L.y_o, L.z_top_k + 3 * s)
            turm = (sx * (L.x_v + L.sturz_x), sy * L.sturz_y, L.z_sturz)
            gestaenge.append(("Sturzstange", abstand(oben, turm)))
            kauf(f"sturz-{sx}-{sy}", "Sturzstange", stab(oben, turm, 1.2 * s), "#566573", pruefen=False)
            aussen_p = (sx * hx, sy * hy, L.z_hebel_kugel)
            innen_p = (sx * L.lk_x, sy * L.y_B, z_kugel)
            name = "Spurstange vorn" if sx > 0 else "Spurstange hinten"
            gestaenge.append((name, abstand(aussen_p, innen_p)))
            kauf(f"spur-{sx}-{sy}", name, stab(aussen_p, innen_p, 1.2 * s), "#566573", pruefen=False)
    ax_, ay_, az_ = L.sv_abtrieb
    spitze = (ax_ + L.servohebel, ay_, az_)
    kauf("servosaver", "Servo-Saver", stab((ax_, ay_, az_), spitze, 2 * s) + zyl_z(ax_, ay_, az_ - 3 * s, az_ + 1.5 * s, 4 * s),
         "#e5e7e9", pruefen=False)
    schieber_kugel = (L.lk_x, L.y_sl, z_kugel)
    gestaenge.append(("Servostange", abstand(spitze, schieber_kugel)))
    kauf("servostange", "Servostange", stab(spitze, schieber_kugel, 1.2 * s), "#566573", pruefen=False)

    # Gekaufte Räder
    if a.bezug["reifen"] == "kaufen":
        rf = t["reifen"]
        r_k = zyl_z(0, 0, 0, rf.breite, rf.aussendurchmesser / 2) - zyl_z(0, 0, -1, rf.breite + 1, rf.innendurchmesser / 2)
        for i, (x, li) in enumerate(zip(rad_x, rad_links)):
            kauf(f"reifen-{i}", f"Reifen {rf.name}", _rad_lage(L, x, li, 0) * r_k, "#2c2c2c",
                 ausnahmen={"felge"})
    if a.bezug["felgen"] == "kaufen":
        fe_ = t["felge"]
        r_in = fe_.sitz_durchmesser / 2 - 1.6 * s
        f_k = zyl_z(0, 0, 0, fe_.breite, fe_.sitz_durchmesser / 2) - zyl_z(0, 0, -1, fe_.breite + 1, r_in)
        f_k += zyl_z(0, 0, 0, 4 * s, r_in + 0.5)
        for i, (x, li) in enumerate(zip(rad_x, rad_links)):
            kauf(f"felge-{i}", f"Felge {fe_.name}", _rad_lage(L, x, li, 0) * f_k, "#d5d8dc",
                 ausnahmen={"reifen-tpu"})

    # Druckteile in die Vorschau
    for dteil in druck:
        for i, k in enumerate(dteil.instanzen):
            vorschau.append(Vorschaukoerper(f"{dteil.id}-{i}", dteil.name, "druck", dteil.baugruppe,
                                            FARBEN.get(dteil.baugruppe, "#d9822b"), k))

    schwerpunkt = _schwerpunkt(a, L, druck, vorschau)
    hinweise += schwerpunkt.pop("hinweise")
    hinweise += _kollisionen(druck, pruefkoerper)
    hinweise += _einlenken(L, druck, [k for n, k, _ in pruefkoerper if n == "Stoßdämpfer"])

    # ---------------------------------------------------------- Stückliste
    kaufliste = _kaufliste(a, L, druck, gestaenge, welle_l, bib, len(plattenloecher))

    # ---------------------------------------------------------- Kennwerte
    hz, rz = L.hz, L.rz
    uebersetzung = (hz.zaehne / rz.zaehne) * (L.diff.riemenscheibe_zaehne / L.z_lp)
    spannung = t["akku"].zellen * 3.7
    v_kmh = mo.kv * spannung / uebersetzung * math.pi * L.rad_d / 1e6 * 60
    gewichte = {tl.id: tl.gewicht or 0 for kat in bib.teile.values() for tl in kat.values()}
    gewicht_kauf = sum(p.menge * gewichte.get(p.teil_id or "", 0) for p in kaufliste)
    gewicht_druck = sum(dt.gewicht_g * dt.menge for dt in druck)
    laenge_ges = max(L.plx1, L.x_v + L.R) - min(L.plx0, L.x_h - L.R)
    breite_ges = L.spur + L.radbreite
    kennwerte_sp = schwerpunkt
    kennwerte: dict[str, str | float] = {
        "Maßstab": konfig.massstab,
        "Antrieb": {"heck_riemen": "Heck, Riemen", "allrad_riemen": "Allrad, Riemen"}.get(konfig.antrieb, konfig.antrieb),
        "Radstand": f"{L.radstand:.0f} mm",
        "Spur": f"{L.spur:.0f} mm",
        "Länge × Breite": f"{laenge_ges:.0f} × {breite_ges:.0f} mm",
        "Raddurchmesser": f"{L.rad_d:.1f} mm",
        "Übersetzung gesamt": f"{uebersetzung:.2f} : 1",
        "Höchstgeschwindigkeit (theoretisch)": f"{v_kmh:.0f} km/h",
        "Riemen hinten": _riemen_text(L, L.z_riemen_h),
        "Gewicht geschätzt": f"{(gewicht_kauf + gewicht_druck) / 1000:.2f} kg "
        f"(davon Druck {gewicht_druck:.0f} g)",
        "Druckteile": f"{sum(dt.menge for dt in druck)} Stück, {len(druck)} verschiedene",
        **kennwerte_sp,
    }
    lk = L.lenk
    kennwerte["Lenkeinschlag innen / außen"] = f"{lk.innen:.0f}° / {lk.aussen:.0f}°"
    kennwerte["Ackermann (bei 20°)"] = f"{lk.ackermann:.0f} %"
    kennwerte["Wendekreis (Durchmesser)"] = f"ca. {lk.wendekreis:.2f} m"
    kennwerte["Servohebel"] = f"Kugelkopf {L.servohebel:.1f} mm von der Servoachse"
    kennwerte["Lenkschieberweg"] = f"± {lk.weg:.1f} mm"
    km = L.kinematik
    kennwerte["Federweg ein / aus"] = (
        f"{km.ein_nutz:.1f} / {km.aus_nutz:.1f} mm (Dämpfer erlaubt {km.ein:.0f} / {km.aus:.0f} mm)"
    )
    kennwerte["Dämpferübersetzung"] = f"{km.uebersetzung:.2f} (Dämpferweg je mm Radweg)"
    sturz_mitte = next((w for z, w in L.sturz_optionen if abs(z - L.z_sturz) < 1e-6), None)
    if sturz_mitte is not None:
        kennwerte["Sturzänderung"] = f"{sturz_mitte:+.1f}° bei {L.sturz_referenz:.0f} mm Einfedern"
    namen = ["unten", "Mitte", "oben"] if len(L.sturz_optionen) == 3 else [f"{i + 1}" for i in range(len(L.sturz_optionen))]
    kennwerte["Sturzstange an der Dämpferbrücke"] = " · ".join(
        f"{n} {w:+.1f}°" for n, (_, w) in zip(namen, L.sturz_optionen) if w is not None
    )
    kennwerte["Sturz einstellen"] = f"1 mm längere Sturzstange ≈ {abs(km.sturz_je_mm_stange):.1f}° weniger negativer Sturz"
    kennwerte["Bump-Steer"] = f"max. {km.bump_steer_max:.2f}° Vorspuränderung im Federweg"
    if a.vorn_angetrieben:
        kennwerte["Riemen vorn"] = _riemen_text(L, L.z_riemen_v)
        kennwerte["Spannrolle"] = (f"{L.riemen_v_abweichung:+.1f} mm Überlänge vorn → Rolle ca. {L.sp_h:.1f} mm "
                                   f"eindrücken (Langloch erlaubt {L.sp_hmax:.1f} mm)")
        hinweise.append(f"Vorderer Riemen läuft mit {L.riemen_v_schraeg:.1f}° Schräglauf zur Mittelwelle")
    hinweise.append("Kinematik ist starr gerechnet (ohne Spiel und Nachgiebigkeit) – Sturz und Vorspur nach dem Aufbau einstellen")
    if profil.status != "kalibriert":
        hinweise.append(f"Druckprofil '{profil.id}' ist noch nicht kalibriert – Passungen sind Startwerte")

    return Ergebnis(konfig=konfig, aufgeloest=a, layout=L, druckteile=druck, kaufliste=kaufliste,
                    vorschau=vorschau, kennwerte=kennwerte, hinweise=_eindeutig(hinweise))


def _riemen_text(L: Layout, z: int | None) -> str:
    if z is None:
        return "–"
    return f"{L.riemen.profil} {L.riemen.breite:g} mm, {z} Z ({z * L.pt:.0f} mm)"


def _eindeutig(liste: list[str]) -> list[str]:
    gesehen, out = set(), []
    for h in liste:
        if h not in gesehen:
            gesehen.add(h)
            out.append(h)
    return out


def _bb_ueberlappt(a, b, tol=0.05) -> bool:
    return not (
        a.max.X < b.min.X + tol or b.max.X < a.min.X + tol
        or a.max.Y < b.min.Y + tol or b.max.Y < a.min.Y + tol
        or a.max.Z < b.min.Z + tol or b.max.Z < a.min.Z + tol
    )


def _kollisionen(druck: list[Druckteil], pruef: list[tuple[str, Part, set[str]]]) -> list[str]:
    meldungen = []
    gemeldet = set()
    for name, k, ausnahmen in pruef:
        kb = k.bounding_box()
        for dteil in druck:
            if dteil.id in ausnahmen:
                continue
            for inst in dteil.instanzen:
                if not _bb_ueberlappt(kb, inst.bounding_box()):
                    continue
                try:
                    vol = (k & inst).volume
                except Exception:
                    continue
                if vol > 2.0 and (name, dteil.name) not in gemeldet:
                    gemeldet.add((name, dteil.name))
                    meldungen.append(f"Kollision: {name} überschneidet {dteil.name} ({vol:.0f} mm³)")
    # Kaufteile untereinander
    for i in range(len(pruef)):
        for j in range(i + 1, len(pruef)):
            n1, k1, _ = pruef[i]
            n2, k2, _ = pruef[j]
            if n1 == n2 or not _bb_ueberlappt(k1.bounding_box(), k2.bounding_box()):
                continue
            if {n1.split()[0], n2.split()[0]} & {"Riemen"} and ("Differential" in n1 + n2):
                continue
            try:
                vol = (k1 & k2).volume
            except Exception:
                continue
            if vol > 2.0 and (n1, n2) not in gemeldet:
                gemeldet.add((n1, n2))
                meldungen.append(f"Kollision: {n1} überschneidet {n2} ({vol:.0f} mm³)")
    return meldungen


def _schwerpunkt(a: Aufgeloest, L: Layout, druck: list[Druckteil], vorschau) -> dict:
    """Schwerpunkt aus allen Körpern mit bekanntem Gewicht (Kaufteile laut Bibliothek, Druckteile
    aus Volumen × Dichte × Füllgrad). Kleinteile wie Schrauben und Lager bleiben außen vor."""
    t = a.teile
    profil = a.profil
    einzel = {
        "akku": t["akku"].gewicht, "servo": t["servo"].gewicht, "regler": t["regler"].gewicht,
        "empfaenger": t["empfaenger"].gewicht, "motor": t["motor"].gewicht,
        "ritzel": t["ritzel"].gewicht, "hauptzahnrad": t["hauptzahnrad"].gewicht,
    }
    praefix = {
        "diff-": t["differential"].gewicht, "daempfer-": t["daempfer"].gewicht,
        "reifen-": t["reifen"].gewicht if "reifen" in t else None,
        "felge-": t["felge"].gewicht if "felge" in t else None,
        "riemenscheibe-": t["riemenscheibe"].gewicht if "riemenscheibe" in t else None,
        "welle-": 10 * L.s ** 3,
    }
    massen: list[tuple[float, tuple[float, float, float]]] = []
    for k in vorschau:
        if k.art != "kauf":
            continue
        g = einzel.get(k.id)
        if g is None:
            g = next((w for p, w in praefix.items() if k.id.startswith(p)), None)
        if g:
            c = k.koerper.center()
            massen.append((g, (c.X, c.Y, c.Z)))
    for d in druck:
        fuell = 1.0 if d.baugruppe == "reifen" else profil.fuellgrad
        for inst in d.instanzen:
            c = inst.center()
            massen.append((inst.volume / 1000 * profil.dichte * fuell, (c.X, c.Y, c.Z)))
    m = sum(g for g, _ in massen)
    sx = sum(g * p[0] for g, p in massen) / m
    sy = sum(g * p[1] for g, p in massen) / m
    sz = sum(g * p[2] for g, p in massen) / m
    vorn = (sx - L.x_h) / L.radstand * 100
    links = (0.5 + sy / L.spur) * 100
    hinweise = []
    if abs(links - 50) > 3:
        seite_leicht = "links" if links < 50 else "rechts"
        y_b = (L.Wp / 2 - 6 * L.s) * (1 if links < 50 else -1)
        ballast = -m * sy / y_b
        hinweise.append(
            f"Gewicht {links:.0f} : {100 - links:.0f} (links : rechts) – mit ca. {abs(ballast):.0f} g Ausgleichsgewicht "
            f"{seite_leicht} am Plattenrand wird es ausgeglichen"
        )
    return {
        "Gewichtsverteilung vorn : hinten": f"{vorn:.0f} : {100 - vorn:.0f}",
        "Gewichtsverteilung links : rechts": f"{links:.0f} : {100 - links:.0f}",
        "Schwerpunkthöhe": f"{sz:.1f} mm über Boden",
        "hinweise": hinweise,
    }


def _einlenken(L: Layout, druck: list[Druckteil], daempfer: list[Part]) -> list[str]:
    """Rad + Achsschenkel vorn links um den Achsschenkelstift drehen und Anschläge suchen."""
    s = L.s
    ks = next(d for d in druck if d.id == "achsschenkel-a").instanzen[0]
    rad = zyl_z(0, 0, 0, L.radbreite, L.R) - zyl_z(0, 0, -1, L.radbreite + 1, L.sitz_d / 2 - 2 * s)
    rad = _rad_lage(L, L.x_v, True, 0) * rad
    koerper = ks + rad
    hindernisse: list[tuple[str, Part]] = []
    for d in druck:
        if d.id in ("achsschenkel-a", "achsschenkel-b", "felge", "reifen-tpu"):
            continue
        for inst in d.instanzen:
            if inst.bounding_box().min.X > 0:  # nur Teile der Vorderachse
                hindernisse.append((d.name, inst))
    hindernisse += [("Stoßdämpfer", k) for k in daempfer if k.bounding_box().min.X > 0]
    achse = Axis((L.x_v, L.y_o, 0), (0, 0, 1))
    meldungen = []
    for richtung, ziel, name in ((1, L.lenk.innen, "kurveninnen"), (-1, L.lenk.aussen, "kurvenaußen")):
        winkel = 2.5
        while winkel <= ziel + 0.01:
            gedreht = koerper.rotate(achse, richtung * winkel)
            bb = gedreht.bounding_box()
            treffer = None
            for hname, h in hindernisse:
                if not _bb_ueberlappt(bb, h.bounding_box()):
                    continue
                try:
                    if (gedreht & h).volume > 2.0:
                        treffer = hname
                        break
                except Exception:
                    continue
            if treffer:
                meldungen.append(
                    f"Kollision beim Einlenken ({name}): Rad/Achsschenkel stößt ab ca. {winkel:.0f}° "
                    f"an {treffer} – Einschlag begrenzen oder Spur vergrößern"
                )
                break
            winkel += 2.5
    return meldungen


def _geschaetzt_text(teil) -> str:
    if not teil.geschaetzt:
        return ""
    return "geschätzt, bitte nachmessen: " + ", ".join(teil.geschaetzt)


def _kaufliste(a: Aufgeloest, L: Layout, druck, gestaenge, welle_l, bib: Bibliothek,
               loecher_platte: int) -> list[Kaufposition]:
    t = a.teile
    s = L.s
    liste: list[Kaufposition] = []
    diffs = 2 if a.vorn_angetrieben else 1

    mengen = {
        "reifen": 4, "felge": 4, "mitnehmer": 4, "radlager": 8, "differential": diffs,
        "daempfer": 4, "motor": 1, "ritzel": 1, "hauptzahnrad": 1, "regler": 1, "servo": 1,
        "akku": 1, "empfaenger": 1, "mittelwellenlager": 4 if a.vorn_angetrieben else 2,
        "riemenscheibe": diffs,
    }
    for rolle, teil in t.items():
        if rolle == "riemen":
            continue
        liste.append(Kaufposition("Kaufteil", f"{ROLLEN_NAMEN[rolle]}: {teil.name}", mengen.get(rolle, 1),
                                  teil.id, teil.quelle, _geschaetzt_text(teil), teil.link))
    dl = a.diff_lager
    liste.append(Kaufposition("Kaufteil", f"Diff-Lager: {dl.name}", 2 * diffs, dl.id, dl.quelle,
                              _geschaetzt_text(dl), dl.link))
    for name, z in [("hinten", L.z_riemen_h)] + ([("vorn", L.z_riemen_v)] if a.vorn_angetrieben else []):
        if z:
            liste.append(Kaufposition("Kaufteil", f"Zahnriemen {name}: {_riemen_text(L, z)}", 1,
                                      L.riemen.id, L.riemen.quelle, link=L.riemen.link))

    # Antriebswellen nach benötigter Länge
    noetig = L.y_k_in - L.diff.breite / 2
    bib_wellen = bib.fuer_massstab("antriebswelle", a.konfig.massstab)
    if bib_wellen:
        w = min(bib_wellen, key=lambda w: abs(w.laenge - noetig))
        hinweis = ""
        if abs(w.laenge - noetig) > w.ausgleich:
            hinweis = f"benötigt {noetig:.1f} mm – keine passende Länge in der Bibliothek"
        liste.append(Kaufposition("Kaufteil", f"Antriebswelle: {w.name}", 2 * diffs, w.id, w.quelle,
                                  hinweis or _geschaetzt_text(w), w.link))
    else:
        liste.append(Kaufposition("Kaufteil", f"Antriebswelle, Einbaulänge {noetig:.1f} mm", 2 * diffs,
                                  hinweis="keine Antriebswelle für diesen Maßstab in der Bibliothek"))
    if not a.vorn_angetrieben:
        liste.append(Kaufposition("Normteil", f"Radachse Ø{L.rl.innen:g} mm mit {L.mw.achse_gewinde}-Gewinde, "
                                  f"ca. {L.tk + L.mw.dicke + 8 * s:.0f} mm", 2))

    sch = a.vorgabe.schraube
    liste += [
        Kaufposition("Normteil", f"Stift Ø{L.stift:g} × {_normlaenge(L.Db)} mm (Querlenker innen)", 4),
        Kaufposition("Normteil", f"Stift Ø{L.stift:g} × {_normlaenge(L.z_ohr_o + 6 * s - L.z_ohr_u0)} mm "
                     "(Achsschenkel)", 4),
        Kaufposition("Normteil", f"Mittelwelle Ø{L.mwl.innen:g} × {welle_l:.0f} mm (Silberstahl)", 1),
        Kaufposition("Normteil", f"Schraube {sch} × {_normlaenge(L.t + 6 * s)} (Platte von unten)", loecher_platte),
        Kaufposition("Normteil", f"Schraube {sch} × {_normlaenge(L.bruecke_t + 6 * s)} (Bulkhead-Brücke)", 8),
        Kaufposition("Normteil", f"Schraube {sch} × {_normlaenge(L.turm_t + 6 * s)} (Dämpferbrücke)", 8),
        Kaufposition("Normteil", f"Schraube {L.motor.loch_gewinde} × {_normlaenge(L.gt_t + 3)} (Motor)", 2),
        Kaufposition("Normteil", f"Schraube {sch} × {_normlaenge(4 * s + 6 * s)} (Servo)", 4),
        Kaufposition("Normteil", f"Schraube {sch} × {_normlaenge(9 * s)} + Distanzhülse (Dämpfer unten)", 4),
        Kaufposition("Normteil", f"Schraube {sch} × {_normlaenge(L.turm_x_ohr0 - L.x_s_off + 4 * s)} + Distanzhülse "
                     "(Dämpfer oben)", 4),
        Kaufposition("Normteil", f"Kugelkopfschraube {sch} (Gestänge)", 18),
        Kaufposition("Kaufteil", f"Servo-Saver passend zum Servo, Kugelkopf in {L.servohebel:.0f} mm Abstand", 1),
        Kaufposition("Normteil", f"Stift Ø{L.schraube_d:g} oder Schraube {sch} (fixiert den hinteren Lenkschieber)", 1),
        Kaufposition("Normteil", f"Madenschraube {sch} (Riemenscheibe)", 1),
        Kaufposition("Normteil", "Klettband 20 mm (Akku)", 1),
    ]
    if any(d.id == "karosseriepfosten" for d in druck):
        liste.append(Kaufposition("Normteil", f"Schraube {sch} × {_normlaenge(L.turm_t + 6 * s + 4)} "
                                  "(Karosseriepfosten)", 8))
    if a.vorn_angetrieben:
        liste.append(Kaufposition(
            "Normteil", f"Schraube M{L.mwl.innen:g} × {_normlaenge(L.sp_b + L.sp_t + 2 * s)} + Mutter + "
            "2 Scheiben (Spannrollenachse; die beiden zusätzlichen Mittelwellenlager sind die Rolle)", 1))
    if any(d.id == "plattenverbinder" for d in druck):
        liste.append(Kaufposition("Normteil", f"Schraube {sch} × {_normlaenge(L.t + 2)} + Mutter "
                                  "(Plattenverbinder)", 4))
    for name in ("Sturzstange", "Spurstange vorn", "Spurstange hinten", "Servostange"):
        laengen = sorted(round(l) for n, l in gestaenge if n == name)
        for laenge in sorted(set(laengen)):
            liste.append(Kaufposition(
                "Normteil", f"{name}: Gewindestange {sch} mit 2 Kugelpfannen, Mitte–Mitte ca. {laenge} mm",
                laengen.count(laenge)))
    return liste
