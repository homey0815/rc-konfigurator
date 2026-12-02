"""Layoutberechnung: aus Grundparametern und Kaufteilen alle Lagen und Maße.

Hier steht die eigentliche Fahrzeuglogik – die Generatoren in teile.py bauen
nur noch nach diesen Zahlen. Fahrzeugkoordinaten siehe geo.py.

Referenzinstanzen: Fahrwerksteile werden für vorn links (x > 0, y > 0)
berechnet und für die anderen Räder gedreht bzw. gespiegelt.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field

from .konfig import Aufgeloest, KonfigFehler
from .kinematik import Ecke, analysiere, bump_steer_max, nutzbereich, sturz_bei, winkel_fuer
from .lenkung import auslegen, geometrie_fuer_ackermann


def gewinde_d(gewinde: str) -> float:
    try:
        return float(gewinde.upper().lstrip("M").replace(",", "."))
    except ValueError:
        return 3.0


def riemenlaenge(c: float, d1: float, d2: float) -> float:
    """Länge eines offenen Riementriebs (Teilkreisdurchmesser d1, d2, Achsabstand c)."""
    return 2 * c + math.pi * (d1 + d2) / 2 + (d1 - d2) ** 2 / (4 * c)


def achsabstand_fuer(laenge: float, d1: float, d2: float) -> float:
    lo, hi = abs(d1 - d2) / 2 + (d1 + d2) / 2 + 0.1, 5000.0
    for _ in range(80):
        mitte = (lo + hi) / 2
        if riemenlaenge(mitte, d1, d2) < laenge:
            lo = mitte
        else:
            hi = mitte
    return (lo + hi) / 2


@dataclass
class Layout:
    a: Aufgeloest
    s: float  # Größenfaktor zu 1:10
    spiel: float  # Bohrungszugabe aus dem Druckprofil
    hinweise: list[str] = field(default_factory=list)

    # wird in berechnen() gefüllt
    def __getattr__(self, name):  # nur für bessere Fehlermeldungen
        raise AttributeError(f"Layout hat kein Maß '{name}' – berechnen() aufgerufen?")


def berechne_layout(a: Aufgeloest) -> Layout:
    v = a.vorgabe
    t = a.teile
    L = Layout(a=a, s=v.faktor, spiel=a.profil.spiel_bohrung)
    s = L.s
    f: list[str] = []

    L.wand = max(v.wand, a.profil.min_wandstaerke)
    L.stift = v.stift_d
    L.schraube_d = v.schraube_d
    L.kern_d = round(v.schraube_d * 0.83, 2)  # Kernloch zum direkten Eindrehen
    L.durch_d = v.schraube_d + 0.3 + a.profil.spiel_bohrung

    # ------------------------------------------------------------- Räder
    if a.bezug["felgen"] == "kaufen":
        felge = t["felge"]
        L.radbreite, L.sitz_d, L.et = felge.breite, felge.sitz_durchmesser, felge.einpresstiefe
    else:
        L.radbreite = t["reifen"].breite if "reifen" in t else v.radbreite
        L.sitz_d = t["reifen"].innendurchmesser if "reifen" in t else v.felgensitz_d
        L.et = a.konfig.felge.einpresstiefe
    if "reifen" in t:
        L.rad_d = t["reifen"].aussendurchmesser
    else:
        L.rad_d = a.konfig.reifen.aussendurchmesser or v.rad_aussendurchmesser
    L.R = L.rad_d / 2

    # ------------------------------------------------------------- Grundmaße
    L.radstand, L.spur = a.radstand, a.spur
    L.z0 = a.bodenfreiheit
    L.t = v.plattendicke
    L.z1 = L.z0 + L.t
    L.z_a = L.R
    L.x_v, L.x_h = L.radstand / 2, -L.radstand / 2

    diff = t["differential"]
    L.diff = diff
    L.diff_lager = dl = a.diff_lager
    L.rl = t["radlager"]
    L.mw = t["mitnehmer"]

    L.Db = max(v.bulkhead_tiefe, dl.aussen + 11 * s)
    L.w0 = diff.breite / 2 + 0.5  # Innenseite Bulkhead-Wange
    L.Wb = diff.breite + 2 * (dl.breite + 2 * s)
    L.r_c = diff.koerper_d / 2 + 1.5 * s
    L.z_bt = L.z_a + max(dl.aussen / 2, L.r_c) + 4 * s
    L.bruecke_t = 4 * s

    # Querlenker
    L.r_t = L.stift / 2 + 2.5 * s
    L.z_l = L.z1 + L.r_t + 1.0 * s
    L.ta = 5 * s
    L.lasche = 5 * s
    L.a_rohr = L.Db - 2 * L.lasche
    L.y_i = L.Wb / 2 + L.r_t + 0.5 * s
    L.hb = 4 * s  # halbe Höhe Querlenker-Außenauge

    # Achsschenkel (aus der Lage der Mitnehmer-Anlagefläche)
    L.y_anl = L.spur / 2 + L.et
    L.y_hex_in = L.y_anl - L.mw.dicke
    L.y_k_out = L.y_hex_in - 0.5
    # Unterer Drehpunkt (Achsschenkelstift) liegt innen neben dem Rad, damit Gabel und
    # Querlenkerauge nicht in die Felge ragen. Nur der obere Teil mit den Lagern sitzt im Rad.
    L.y_rad_innen = L.spur / 2 - L.radbreite / 2
    L.y_o = min(L.y_k_out - (L.r_t + 3 * s), L.y_rad_innen - 1 - L.r_t - 3 * s)
    L.tk = 2 * L.rl.breite + 4 * s  # Lagerbreite des Achsschenkels
    L.y_k_in = L.y_k_out - L.tk  # inneres Radlager / Anschluss Antriebswelle
    L.y_k_koerper = min(L.y_k_in, L.y_o - L.r_t - 1 * s)  # Innenkante Achsschenkel
    L.z_top_k = L.z_a + L.rl.aussen / 2 + 4 * s
    L.k_x = 7 * s  # halbe Achsschenkelbreite in X
    L.ohr_t = 4 * s
    L.z_ohr_u0 = L.z_l - L.hb - 0.4 * s - L.ohr_t
    L.z_ohr_o = L.z_l + L.hb + 0.4 * s
    if L.y_o - L.y_i < L.r_t * 2 + 5 * s:
        f.append(
            f"Spur {L.spur:.0f} mm ist zu schmal für Differential und Achsschenkel "
            f"(Querlenker wären nur {L.y_o - L.y_i:.1f} mm lang)"
        )
    if L.z_ohr_u0 < 1:
        f.append("Bodenfreiheit zu gering: Achsschenkel würde am Boden schleifen")
    if L.z_ohr_o > L.z_a - L.rl.aussen / 2 - 1 * s:
        f.append(
            "Raddurchmesser zu klein für die Fahrwerkshöhe – größere Räder oder weniger Bodenfreiheit"
        )
    if L.z_a - L.r_c < L.z1 + 0.5:
        f.append(
            f"Differential (Ø{diff.koerper_d} mm) passt nicht über die Chassisplatte – größere Räder oder weniger Bodenfreiheit"
        )

    # Dämpfer
    d = t["daempfer"]
    L.daempfer = d
    # Dämpfer unten möglichst weit außen, aber mit Abstand zum (einlenkenden) Achsschenkel
    # Der Dämpfer steht vor dem Achsschenkel (in X), damit sein Fußpunkt weit außen am Querlenker
    # sitzen kann (Ausleger am Querlenker). Grenze ist dann nur das einlenkende Rad.
    r_d = d.koerper_d / 2
    L.x_s_off = L.k_x + r_d + 1.5 * s
    tm = a.konfig.lenkung.einschlag + 2
    w_in = L.y_rad_innen - L.y_o
    rad = (-L.R, L.R, w_in, w_in + L.radbreite)
    schenkel = (-L.k_x, L.k_x, L.y_k_koerper - L.y_o - 1 * s, L.R)
    dd = L.r_t + 3 * s
    while dd < L.y_o - L.y_i and not (
        _schwenk_frei(L.x_s_off, -dd, rad, r_d + 1.5 * s, tm)
        and _schwenk_frei(L.x_s_off, -dd, schenkel, r_d + 1 * s, tm)
    ):
        dd += 0.25
    L.y_s = min(L.y_o - dd, L.y_i + 0.75 * (L.y_o - L.y_i))
    if L.y_s < L.y_i + L.r_t + 2 * s:
        f.append("Dämpfer zu dick für die Querlenkerlänge – schlankere Dämpfer oder breitere Spur wählen")
    # Dämpferbrücke: unterer Teil an den Wangen, oben ein nach außen gekröpfter Ausleger,
    # an dessen Rückseite der Dämpfer hängt
    L.turm_t = 4 * s
    L.turm_y_unten = L.y_s - r_d - 1 * s
    L.turm_x_ohr0 = L.x_s_off + r_d + 1 * s  # relativ zur Achse
    L.turm_x_ohr1 = L.turm_x_ohr0 + 4 * s
    # Sturzstangen-Kugelkopf an der Dämpferbrücke: vorn, wenn die Stange am Dämpfer vorbeikommt,
    # sonst auf der Rückseite der Brücke
    L.sturz_x, L.sturz_y = L.Db / 2 + L.turm_t + 2 * s, L.Wb / 2 + 3 * s
    L.sturz_hinten = _strecke_abstand(L.x_s_off, L.y_s, L.sturz_x, L.sturz_y, 0, L.y_o) < r_d + 2.5 * s
    if L.sturz_hinten:
        # so weit nach hinten wie nötig (höchstens bis 6s hinter die Brücke)
        for k in range(12):
            L.sturz_x, L.sturz_y = L.Db / 2 - (3 + 0.25 * k) * s, L.Wb / 2 + 4 * s
            if _strecke_abstand(L.x_s_off, L.y_s, L.sturz_x, L.sturz_y, 0, L.y_o) >= r_d + 2.2 * s:
                break
        if _strecke_abstand(L.x_s_off, L.y_s, L.sturz_x, L.sturz_y, 0, L.y_o) < r_d + 2 * s:
            L.hinweise.append("Sturzstange läuft dicht am Dämpfer vorbei – nach dem Aufbau prüfen")
    L.z_ls = L.z_l + 6 * s
    L.z_sh = L.z_ls + d.laenge - 0.3 * d.hub
    L.turm_t = 4 * s
    L.z_turm_top = L.z_sh + 6 * s
    L.z_sturz = L.z_top_k + 6 * s
    L.z_kroepfung = L.z_sh - 4 * s - (L.turm_x_ohr0 - L.Db / 2)

    # ------------------------------------------------------------- Antrieb
    rm = t["riemen"]
    L.riemen = rm
    L.pt = rm.teilung
    L.riemen_t = 0.63 * rm.teilung  # Gesamtdicke (Zahn + Rücken), Richtwert
    L.d_diff = diff.riemenscheibe_zaehne * L.pt / math.pi
    L.rs_gedruckt = "riemenscheibe" not in t
    if not L.rs_gedruckt:
        L.z_lp = t["riemenscheibe"].zaehne
        L.wp = t["riemenscheibe"].breite
        L.rs_abstand = L.wp + 1 * s
    else:
        # Maße wie in generatoren.rad_antrieb.riemenscheibe
        L.z_lp = v.mittelwelle_zaehne
        L.rs_bord = 1.0 * s
        L.rs_spur_b = rm.breite + 1.0
        L.wp = L.rs_spur_b
        L.rs_abstand = L.rs_spur_b + L.rs_bord
    L.d_lp = L.z_lp * L.pt / math.pi
    hz, rz, mo, mwl = t["hauptzahnrad"], t["ritzel"], t["motor"], t["mittelwellenlager"]
    L.hz, L.rz, L.motor, L.mwl = hz, rz, mo, mwl
    L.r_spur = hz.modul * hz.zaehne / 2
    L.r_ritzel = rz.modul * rz.zaehne / 2
    L.r_mot = mo.durchmesser / 2
    L.z_m = max(L.z_a, L.z1 + L.r_spur + 2 * s, L.z1 + L.r_mot + 2 * s, L.z1 + L.d_lp / 2 + 3 * s)

    L.y_r = diff.riemenscheibe_versatz
    L.y_r2 = L.y_r + L.rs_abstand if a.vorn_angetrieben else None
    y_letzte = L.y_r2 if L.y_r2 is not None else L.y_r
    if L.rs_gedruckt:
        L.rs_y0 = L.y_r - L.rs_spur_b / 2 - L.rs_bord
        L.y_pmax = y_letzte + L.rs_spur_b / 2 + 1.5 * s + 0.6 * s + 4 * s  # Bord + Deckel + Nabe
    else:
        L.y_pmax = y_letzte + L.wp / 2
    L.bock_y0 = L.y_pmax + 1 * s
    L.bock_y1 = L.bock_y0 + mwl.breite + 2 * s
    L.y_sp = L.bock_y1 + 1 * s + hz.breite / 2
    L.gt_t = max(4 * s, mwl.breite + 1.5 * s)
    L.gt_y0 = L.y_sp + hz.breite / 2 + 1 * s
    L.gt_y1 = L.gt_y0 + L.gt_t
    L.y_f = L.gt_y1
    if L.y_f - L.y_sp > mo.welle_laenge - rz.breite / 2:
        f.append(
            f"Motorwelle zu kurz: Ritzel muss {L.y_f - L.y_sp:.1f} mm vor der Motorstirnfläche sitzen, "
            f"Welle hat {mo.welle_laenge} mm"
        )
    L.a_g = hz.modul * (hz.zaehne + rz.zaehne) / 2
    L.bock_xh = mwl.aussen / 2 + 3 * s  # halbe Bockbreite

    # Hinterer Riemen: lieferbare Länge wählen, Mittelwelle danach platzieren
    x_m_ziel = v.mittelwelle_x_anteil * L.radstand
    # Motor sitzt hinter der Mittelwelle: Abstand zur Hinterachse (Bulkhead, ggf. Rad)
    motor_y_ende = L.y_f + mo.laenge
    rad_innen = L.spur / 2 - L.radbreite / 2
    frei_hinten = max(L.Db / 2 + 6 * s, L.R + 3 * s if motor_y_ende > rad_innen - 2 * s else 0)
    c_min_motor = frei_hinten + L.a_g + L.r_mot
    c_min = max(c_min_motor, L.Db / 2 + L.bock_xh + 6 * s, (L.d_diff + L.d_lp) / 2 + 5 * s)
    c_max = L.radstand * 0.75
    kandidaten = []
    for z in rm.zaehne:
        c = achsabstand_fuer(z * L.pt, L.d_diff, L.d_lp)
        if c_min <= c <= c_max:
            kandidaten.append((abs((L.x_h + c) - x_m_ziel), z, c))
    L.z_riemen_v = None
    if not kandidaten:
        f.append(
            f"Kein lieferbarer Riemen der Reihe '{rm.name}' passt für den Hinterachsantrieb "
            f"(Achsabstand {c_min:.0f}–{c_max:.0f} mm)"
        )
        L.z_riemen_h, L.c_h = None, (c_min + c_max) / 2
        L.x_m = L.x_h + L.c_h
    elif not a.vorn_angetrieben:
        _, L.z_riemen_h, L.c_h = min(kandidaten)
        L.x_m = L.x_h + L.c_h
    else:
        # Allrad: Mittelwelle sitzt exakt für den hinteren Riemen. Der vordere Riemen wird etwas
        # länger als nötig gewählt; den Überschuss nimmt eine Spannrolle auf dem oberen Trum auf.
        bestes = None
        for _, zh, ch in kandidaten:
            xh = L.x_h + ch
            c_v = L.x_v - xh
            if not (c_min <= c_v <= c_max) or abs(xh - x_m_ziel) > 0.12 * L.radstand:
                continue
            noetig = riemenlaenge(c_v, L.d_diff, L.d_lp)
            dl_max = _spann_dl(c_v, _spann_hmax(L))
            for zv in rm.zaehne:
                ueber = zv * L.pt - noetig
                if 0.15 * s <= ueber <= dl_max:
                    wert = abs(xh - x_m_ziel) + 2 * ueber
                    if bestes is None or wert < bestes[0]:
                        bestes = (wert, zh, ch, zv)
        if bestes is None:
            _, L.z_riemen_h, L.c_h = min(kandidaten)
        else:
            _, L.z_riemen_h, L.c_h, L.z_riemen_v = bestes
        L.x_m = L.x_h + L.c_h
    L.x_mot = L.x_m - L.a_g

    if a.vorn_angetrieben:
        L.c_v = L.x_v - L.x_m
        if L.z_riemen_v is None:
            noetig = riemenlaenge(L.c_v, L.d_diff, L.d_lp)
            laenger = [z for z in rm.zaehne if z * L.pt >= noetig]
            L.z_riemen_v = min(laenger) if laenger else max(rm.zaehne)
        ab_v = L.z_riemen_v * L.pt - riemenlaenge(L.c_v, L.d_diff, L.d_lp)
        L.riemen_v_abweichung = ab_v
        _spannrolle_auslegen(L, ab_v)
        L.riemen_v_schraeg = math.degrees(math.atan2(L.y_r2 - L.y_r, L.c_v))

    # ------------------------------------------------------------- Chassis
    L.Wp = v.plattenbreite
    L.plx0 = L.x_h - v.ueberhang_hinten
    L.plx1 = L.x_v + v.ueberhang_vorn

    # Lenkung: Lenkführung mit Schieber hinter dem vorderen Bulkhead, gleiche Teile hinten
    # (dort fixiert, die Spurstangen stellen die Vorspur ein). Hier nur die Lage in X;
    # Querlage der Spurstangenpunkte und Höhe folgen am Ende (Riemen, Bump-Steer).
    lo = a.konfig.lenkung
    L.lf_xh = 4.5 * s  # halbe Tiefe der Lenkführung
    L.lk_x = L.x_v - L.Db / 2 - 1.5 * s - L.lf_xh
    L.schieber_t = 4 * s  # Querschnitt Schieber (X und Z)
    L.lf_wand = 2.5 * s

    # Servo: liegend, längs, auf der rechten Seite (−y), hinter der Lenkführung
    sv = t["servo"]
    L.servo = sv
    L.post_xh = 3 * s
    L.sv_y0 = -(L.Wp / 2 - 1 * s)
    L.sv_y1 = L.sv_y0 + sv.breite
    L.sv_z0 = L.z1 + 2 * s
    L.sv_xc = L.lk_x - L.lf_xh - 1.5 * s - L.post_xh - sv.laschen_lochabstand / 2
    L.sv_abtrieb = (L.sv_xc + sv.laenge / 2 - sv.abtrieb_versatz, (L.sv_y0 + L.sv_y1) / 2,
                    L.sv_z0 + sv.hoehe + 3 * s)

    # Akku: rechts, vor dem Servo begrenzt, hinten von der Hinterachse
    ak = t["akku"]
    L.akku = ak
    L.ah_t = 5 * s  # Dicke Akkuhalter
    L.ak_x1 = L.sv_xc - sv.laschen_lochabstand / 2 - L.post_xh - 1.5 * s - L.ah_t
    L.ak_x0 = L.ak_x1 - ak.laenge
    L.ak_y0 = -(L.Wp / 2 - 1 * s)
    L.ak_y1 = L.ak_y0 + ak.breite
    if L.ak_x0 - L.ah_t < -L.lk_x + L.lf_xh + 1.5 * s:
        f.append(
            f"Akku ({ak.laenge:.0f} mm) zu lang für den Radstand – kürzeren Akku oder längeren Radstand wählen"
        )
    if L.ak_y1 > L.y_r - L.wp / 2 - 1 * s:
        f.append("Akku zu breit: er würde den Riemen berühren – schmaleren Akku oder breitere Platte wählen")

    # Elektronik links (+y), vor der Mittelwelle
    L.el_x0 = L.x_m + max(L.r_spur, L.bock_xh, L.d_lp / 2 + 2 * s) + 3 * s
    L.el_x1 = L.lk_x - L.lf_xh - 2 * s - 3 * s - 3 * s  # vor Bein + Fuß der Lenkführung
    L.el_y0 = (L.y_pmax if a.vorn_angetrieben else max(L.ak_y1, 0)) + 2 * s
    L.el_ymax = L.Wp / 2 + 10 * s

    # Karosseriehalter und Spurstangenpunkte
    L.y_pfosten = L.Wb / 2 - 4 * s
    L.pfosten_z = (L.z_sh - 2 * s, L.z_sh + 3.5 * s)
    L.karosserie_h = v.karosserie_hoehe

    # Höhe der Lenkung: über den Riemen hinweg (gleiche Teile vorn und hinten)
    rm_halb = L.riemen.breite / 2
    riemen = [((L.x_h, L.z_a + L.d_diff / 2, L.y_r), (L.x_m, L.z_m + L.d_lp / 2, L.y_r))]
    if a.vorn_angetrieben:
        riemen.append(((L.x_m, L.z_m + L.d_lp / 2, L.y_r2), (L.x_v, L.z_a + L.d_diff / 2, L.y_r)))
    L.z_s = L.z_top_k + 2 * s
    y_riemen_max = -1e9
    for x in (L.lk_x, -L.lk_x):
        for (x1, z1, y1), (x2, z2, y2) in riemen:
            if min(x1, x2) - 5 <= x <= max(x1, x2) + 5:
                t_ = (x - x1) / (x2 - x1)
                z_oben = z1 + t_ * (z2 - z1)
                L.z_s = max(L.z_s, z_oben + 1.5 * s + L.lf_wand + 0.3 + L.schieber_t / 2)
                y_riemen_max = max(y_riemen_max, y1 + t_ * (y2 - y1) + rm_halb)
    # Differential ragt über die Bulkhead-Wangen hinaus: Lenkführung darüber hinweg
    if L.lk_x + L.lf_xh > L.x_v - L.r_c - 0.5 * s:
        L.z_s = max(L.z_s, L.z_a + L.r_c + 1.5 * s + L.lf_wand + 0.3 + L.schieber_t / 2)
    L.z_lenk_oben = L.z_s + L.schieber_t / 2  # Oberkante Schieber = Oberkante Lenkhebel
    L.z_kugel = L.z_lenk_oben + 3 * s  # Kugelmitte der Spurstangen

    if f:
        raise KonfigFehler(f)

    _sturz_auslegen(L)
    _lenkung_auslegen(L, f)
    if f:
        raise KonfigFehler(f)
    _kinematik(L)
    return L


def _ecke(L: Layout, y_b: float | None = None, z_sturz: float | None = None) -> Ecke:
    """Gelenkpunkte vorn links für die Kinematik."""
    s = L.s
    d = L.daempfer
    turm_x = L.x_v + L.sturz_x
    hx, hy = getattr(L, "lenkhebel", (L.lk_x, L.y_o - 5 * s))
    return Ecke(
        lenker_innen=(L.x_v, L.y_i, L.z_l),
        lenker_aussen=(L.x_v, L.y_o, L.z_l),
        sturz_oben_ks=(L.x_v, L.y_o, L.z_top_k + 3 * s),
        sturz_oben_turm=(turm_x, L.sturz_y, z_sturz if z_sturz is not None else L.z_sturz),
        radmitte=(L.x_v, L.spur / 2, L.z_a),
        lenkhebel=(hx, hy, getattr(L, "z_hebel_kugel", L.z_kugel)),
        spurstange_innen=(L.lk_x, y_b if y_b is not None else getattr(L, "y_B", L.y_i + 2 * s), L.z_kugel),
        daempfer_unten=(L.x_v + L.x_s_off, L.y_s, L.z_ls),
        daempfer_oben=(L.x_v + L.x_s_off, L.y_s, L.z_sh),
        daempfer_min=d.laenge - d.hub,
        daempfer_max=d.laenge,
        bodenfreiheit=L.z0,
    )


def _sturz_auslegen(L: Layout) -> None:
    """Drei Löcher für die Sturzstange in der Dämpferbrücke; das mittlere trifft die gewünschte
    Sturzänderung beim Einfedern, die anderen liegen je 3s darüber und darunter."""
    s = L.s
    ziel = L.a.konfig.fahrwerk.sturz_aenderung
    L.sturz_referenz = 5 * s  # Einfederweg, auf den sich die Sturzänderung bezieht
    z_ks = L.z_top_k + 3 * s
    z_min = L.z_l + L.r_t + 2 * s + 6 * s
    z_max = min(L.z_turm_top - 6 * s, L.z_kroepfung - 3 * s)
    e = _ecke(L, z_sturz=z_ks)
    turm = e.sturz_oben_turm

    def wert(z):
        return sturz_bei(e, (turm[0], turm[1], z), L.sturz_referenz)

    lo, hi = z_min, z_max
    w_lo, w_hi = wert(lo), wert(hi)
    if w_lo is None or w_hi is None:
        z = z_ks
    else:
        # tiefer liegender Anlenkpunkt -> negativere Sturzänderung
        z = None
        if (w_lo - ziel) * (w_hi - ziel) > 0:
            z = lo if abs(w_lo - ziel) < abs(w_hi - ziel) else hi
            L.hinweise.append(
                f"Sturzänderung {ziel:+.1f}° ist mit der Dämpferbrücke nicht genau erreichbar – nächster Wert gewählt"
            )
        else:
            for _ in range(40):
                m = (lo + hi) / 2
                wm = wert(m)
                if wm is None:
                    break
                if (w_lo - ziel) * (wm - ziel) <= 0:
                    hi, w_hi = m, wm
                else:
                    lo, w_lo = m, wm
            z = (lo + hi) / 2
    L.z_sturz = z
    L.sturz_loecher = [zz for zz in (z - 3 * s, z, z + 3 * s) if z_min - 3 * s <= zz <= z_max + 3 * s]
    L.sturz_optionen = []
    for zz in L.sturz_loecher:
        w = sturz_bei(e, (turm[0], turm[1], zz), L.sturz_referenz)
        L.sturz_optionen.append((zz, w))


def _lenkung_auslegen(L: Layout, f: list[str]) -> None:
    """Spurstangen-Innenpunkt (Querlage y_B) und Höhe des Kugelkopfs am Lenkhebel so wählen,
    dass sich die Vorspur beim Federn kaum ändert (Bump-Steer). Ackermann wird über den
    Lenkhebelwinkel gehalten. Beides hängt voneinander ab, deshalb ein paar Durchläufe."""
    s = L.s
    lo = L.a.konfig.lenkung
    L.z_hebel_kugel = L.z_kugel
    y_b = L.y_i + 2 * s
    h = 0.0
    hoehe_min, hoehe_max = L.z_top_k + 3 * s - L.z_kugel, 12 * s  # Hebel nicht unter den Achsschenkel

    def ackermann_fuer(y):
        L.lenk_geo, L.lenk = geometrie_fuer_ackermann(
            x_k=L.x_v, y_k=L.y_o, x_s=L.lk_x, y_s=y, radstand=L.radstand,
            soll_prozent=lo.ackermann, einschlag=lo.einschlag,
        )
        L.lenkhebel = (L.x_v + L.lenk_geo.arm[0], L.y_o + L.lenk_geo.arm[1])

    ackermann_fuer(y_b)
    e0 = _ecke(L, y_b=y_b)
    ein_n, aus_n = nutzbereich(e0)
    thetas = winkel_fuer(e0, ein_n, aus_n, 11)

    guide_oben = L.z_s + L.schieber_t / 2 + 0.3 + L.lf_wand

    def zulaessig(y, hh):
        breite = y + L.lenk.weg + 1 * s + 5.5 * s  # halbe Breite der Lenkführung
        if breite > L.Wp / 2 - 0.5 * s:
            return False
        if L.z_kugel + hh - 7 * s >= guide_oben + 0.5:
            return True  # Lenkhebel läuft über die Lenkführung hinweg
        w = math.radians(lo.einschlag + 3)
        ax, ay = L.lenk_geo.arm
        y_ende = L.y_o + ax * math.sin(w) + ay * math.cos(w)
        return y_ende - 3 * s >= breite + 1 * s

    def bewertung(y, hh):
        if not zulaessig(y, hh):
            return float("inf")
        L.z_hebel_kugel = L.z_kugel + hh
        try:
            return bump_steer_max(_ecke(L, y_b=y), thetas)
        except Exception:
            return float("inf")

    for _ in range(3):
        y_max = L.lenkhebel[1] - 8 * s
        for _ in range(2):
            kandidaten = [7 * s + i * 0.5 * s for i in range(int((y_max - 7 * s) / (0.5 * s)) + 1)]
            y_b = min(kandidaten, key=lambda y: bewertung(y, h))
            kandidaten = [hoehe_min + i * 0.5 * s for i in range(int((hoehe_max - hoehe_min) / (0.5 * s)) + 1)]
            h = min(kandidaten, key=lambda hh: bewertung(y_b, hh))
        alt = L.lenkhebel
        ackermann_fuer(y_b)
        if abs(alt[1] - L.lenkhebel[1]) < 0.1:
            break
    L.y_B = y_b
    L.z_hebel_kugel = L.z_kugel + h
    L.hinweise += L.lenk.hinweise
    if L.lenk_geo.spurstange < 6 * s:
        f.append("Spurstangen wären zu kurz – breitere Spur oder schmaleres Differential wählen")

    # Servohebel
    servo_rad = math.radians(lo.servo_weg)
    L.servohebel = max(6 * s, L.lenk.weg / math.sin(servo_rad))
    platz = L.lk_x - L.schieber_t / 2 - L.sv_abtrieb[0] - 3 * s  # Servostange mindestens 3s lang
    if L.servohebel > platz:
        noetig = L.servohebel
        L.servohebel = max(platz, 4 * s)
        L.lenk = auslegen(L.lenk_geo, lo.einschlag, max_weg=L.servohebel * math.sin(servo_rad))
        L.hinweise.append(
            f"Servohebel bräuchte {noetig:.1f} mm, Platz ist für {L.servohebel:.1f} mm: Einschlag auf "
            f"{L.lenk.innen:.0f}° begrenzt – größeren Servoweg einstellen, falls das Servo mehr kann"
        )

    # Lenkführung: Körper über die ganze Schieberbreite, Kugelköpfe durch Langlöcher oben,
    # Beine außen an den Enden (dort stören weder Riemen noch Differential)
    L.u_max = L.lenk.weg + 1 * s
    # Servostange sitzt mit auf dem rechten Spurstangen-Kugelkopf (zwei Pfannen übereinander)
    L.y_sl = -L.y_B
    L.lf_hb = L.y_B + L.u_max + 2.5 * s + 3 * s  # halbe Breite des Führungskörpers
    L.lf_bein0 = L.lf_hb - 5 * s
    if L.lf_hb > L.Wp / 2 - 0.5 * s:
        f.append("Lenkung: die Lenkführung wäre breiter als die Chassisplatte – breitere Platte wählen")
    # Platz neben den Querlenkerlaschen und dem Servo prüfen
    if L.lf_bein0 < L.y_i + L.r_t + 2 * s and L.lk_x + L.lf_xh > L.x_v - L.Db / 2 - 0.5:
        f.append("Lenkung: die Füße der Lenkführung stoßen an die Querlenkerlaschen")


def _kinematik(L: Layout) -> None:
    L.kinematik = analysiere(_ecke(L))
    L.hinweise += L.kinematik.hinweise


def _schwenk_frei(px: float, py: float, rechteck, r: float, winkel: float) -> bool:
    """Prüft in der Draufsicht, ob ein Kreis (Mittelpunkt px/py relativ zum Achsschenkelstift,
    Radius r) frei bleibt, wenn sich das Rechteck um den Stift um ±winkel dreht."""
    x0, x1, y0, y1 = rechteck
    t = -winkel
    while t <= winkel + 1e-9:
        c, sn = math.cos(math.radians(t)), math.sin(math.radians(t))
        qx, qy = c * px + sn * py, -sn * px + c * py
        if math.hypot(max(x0 - qx, 0, qx - x1), max(y0 - qy, 0, qy - y1)) < r:
            return False
        t += 1
    return True


def _strecke_abstand(px: float, py: float, ax: float, ay: float, bx: float, by: float) -> float:
    """Abstand des Punkts p von der Strecke a–b (Draufsicht)."""
    vx, vy = bx - ax, by - ay
    t = max(0.0, min(1.0, ((px - ax) * vx + (py - ay) * vy) / (vx * vx + vy * vy)))
    return math.hypot(px - ax - t * vx, py - ay - t * vy)


def _spann_hmax(L: Layout) -> float:
    """Größte Durchbiegung des oberen Trums durch die Spannrolle (Abstand der Trume in der Mitte)."""
    luecke = (L.d_diff + L.d_lp) / 2 - 2 * L.riemen_t
    return 0.55 * luecke


def _spann_dl(c: float, h: float) -> float:
    """Längengewinn, wenn das Trum (Länge c) in der Mitte um h ausgelenkt wird."""
    return 2 * math.hypot(c / 2, h) - c


def _spannrolle_auslegen(L: Layout, ueber: float) -> None:
    """Spannrolle (zwei Kugellager auf einer Schraube) in der Mitte des oberen vorderen Trums.
    Halter steht auf der Chassisplatte, die Achse sitzt in einem senkrechten Langloch."""
    s = L.s
    L.sp_r = L.mwl.aussen / 2
    L.sp_b = 2 * L.mwl.breite
    L.sp_x = (L.x_v + L.x_m) / 2
    L.sp_y = (L.y_r + L.y_r2) / 2
    z_trum = (L.z_a + L.d_diff / 2 + L.z_m + L.d_lp / 2) / 2  # Teilkreislinie oben, Mitte
    L.sp_hmax = _spann_hmax(L)
    a = L.c_v / 2
    if ueber <= 0:
        h = 0.0
    else:
        h = math.sqrt(max((a + ueber / 2) ** 2 - a * a, 0))
    L.sp_h = h
    rueck = L.riemen_t / 2  # Riemenrücken über der Teilkreislinie (vereinfacht)
    L.sp_z = z_trum + rueck + L.sp_r - h
    L.sp_z_oben = z_trum + rueck + L.sp_r + 1 * s
    L.sp_z_unten = z_trum + rueck + L.sp_r - L.sp_hmax
    L.sp_t = 4 * s
    L.sp_y_wand = L.sp_y + L.sp_b / 2 + 0.6 * s  # Innenseite des Halters (Scheibe dazwischen)
    if ueber < 0:
        L.hinweise.append(
            f"Vorderer Riemen ist {-ueber:.1f} mm zu kurz – Mittelwelle lässt sich so nicht montieren; "
            "anderen Radstand oder andere Riemenreihe wählen"
        )
    elif h > L.sp_hmax + 0.01:
        dl_max = _spann_dl(L.c_v, L.sp_hmax)
        # Radstand ändern verschiebt den Bedarf des vorderen Riemens um 2 mm je mm Radstand
        ziel = dl_max / 2
        schritt = L.pt * _zahnschritt(L.riemen.zaehne)
        delta = min(((ueber - ziel) / 2, (ueber - schritt - ziel) / 2), key=abs)
        L.hinweise.append(
            f"Vorderer Riemen hat {ueber:.1f} mm Überlänge – mehr als die Spannrolle aufnehmen kann "
            f"(max. {dl_max:.1f} mm). Abhilfe: Radstand auf ca. {L.radstand + delta:.1f} mm "
            f"({delta:+.1f} mm) ändern, dann passt das Riemenpaar mit Spannrolle."
        )


def _zahnschritt(zaehne: list[int]) -> int:
    """Kleinster Abstand zwischen lieferbaren Zähnezahlen der Riemenreihe."""
    z = sorted(set(zaehne))
    return min((b - a for a, b in zip(z, z[1:])), default=1)
