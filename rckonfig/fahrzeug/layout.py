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
    L.y_s = min(L.y_i + 0.65 * (L.y_o - L.y_i), L.y_k_koerper - d.koerper_d / 2 - 2 * s - 0.5)
    if L.y_s < L.y_i + L.r_t + 2 * s:
        f.append("Dämpfer zu dick für die Querlenkerlänge – schlankere Dämpfer oder breitere Spur wählen")
    L.z_ls = L.z_l + 6 * s
    L.x_s_off = 3.5 * s  # Dämpferachse vor der Querlenkermitte (nach außen)
    L.z_sh = L.z_ls + d.laenge - 0.3 * d.hub
    L.turm_t = 4 * s
    L.z_turm_top = L.z_sh + 6 * s
    L.z_sturz = L.z_top_k + 6 * s

    # ------------------------------------------------------------- Antrieb
    rm = t["riemen"]
    L.riemen = rm
    L.pt = rm.teilung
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
    if not kandidaten:
        f.append(
            f"Kein lieferbarer Riemen der Reihe '{rm.name}' passt für den Hinterachsantrieb "
            f"(Achsabstand {c_min:.0f}–{c_max:.0f} mm)"
        )
        L.z_riemen_h, L.c_h = None, (c_min + c_max) / 2
    else:
        _, L.z_riemen_h, L.c_h = min(kandidaten)
    L.x_m = L.x_h + L.c_h
    L.x_mot = L.x_m - L.a_g

    L.z_riemen_v = None
    if a.vorn_angetrieben:
        L.c_v = L.x_v - L.x_m
        noetig = riemenlaenge(L.c_v, L.d_diff, L.d_lp)
        z = min(rm.zaehne, key=lambda z: abs(z * L.pt - noetig))
        L.z_riemen_v = z
        L.riemen_v_abweichung = z * L.pt - noetig
        if abs(L.riemen_v_abweichung) > 0.75:
            L.hinweise.append(
                f"Vorderer Riemen: nächste lieferbare Länge weicht {L.riemen_v_abweichung:+.1f} mm ab – "
                "Spannrolle oder Langlöcher im Mittelwellenbock vorsehen"
            )
        L.riemen_v_schraeg = math.degrees(math.atan2(L.y_r2 - L.y_r, L.c_v))

    # ------------------------------------------------------------- Chassis
    L.Wp = v.plattenbreite
    L.plx0 = L.x_h - v.ueberhang_hinten
    L.plx1 = L.x_v + v.ueberhang_vorn

    # Lenkung: Lenkführung mit Schieber hinter dem vorderen Bulkhead, gleiche Teile hinten
    # (dort fixiert, die Spurstangen stellen die Vorspur ein)
    lo = a.konfig.lenkung
    L.lf_xh = 4.5 * s  # halbe Tiefe der Lenkführung
    L.lk_x = L.x_v - L.Db / 2 - 1.5 * s - L.lf_xh
    L.y_B = L.y_i + 2 * s
    L.lenk_geo, L.lenk = geometrie_fuer_ackermann(
        x_k=L.x_v, y_k=L.y_o, x_s=L.lk_x, y_s=L.y_B, radstand=L.radstand,
        soll_prozent=lo.ackermann, einschlag=lo.einschlag,
    )
    L.hinweise += L.lenk.hinweise
    L.lenkhebel = (L.x_v + L.lenk_geo.arm[0], L.y_o + L.lenk_geo.arm[1])
    if L.lenk_geo.spurstange < 6 * s:
        f.append("Spurstangen wären zu kurz – breitere Spur oder schmaleres Differential wählen")
    L.u_max = L.lenk.weg + 1 * s
    L.schieber_t = 4 * s  # Querschnitt Schieber (X und Z)
    L.lf_wand = 2.5 * s
    L.lf_hb = L.y_B - L.u_max - 3 * s  # halbe Breite des Führungskörpers
    L.y_sl = -(L.y_B + 5 * s)  # Kugelkopf für die Servostange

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
    L.pfosten_z = (L.z_sh - 8 * s, L.z_sh - 2 * s)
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
    L.lf_bein_x1 = min(L.lk_x, L.x_v - L.r_c - 0.5 * s)  # Beine enden vor dem Diff
    L.lf_bein_x0 = L.lk_x - L.lf_xh - 2 * s  # Beine stehen etwas zur Mitte hin über
    if L.lf_bein_x1 - L.lf_bein_x0 < 3 * s:
        f.append("Lenkung: zwischen Servo und Differential ist zu wenig Platz für die Lenkführung")
    L.lf_bein0 = L.lf_hb - 5 * s  # Innenkante der Füße der Lenkführung
    if L.lf_bein0 < y_riemen_max + 1.5 * s or L.lf_bein0 < 2 * s:
        f.append(
            "Lenkung: neben dem Riemen ist kein Platz für die Füße der Lenkführung – "
            "breitere Spur oder weniger Lenkeinschlag wählen"
        )
    L.z_lenk_oben = L.z_s + L.schieber_t / 2  # Oberkante Schieber = Oberkante Lenkhebel

    if f:
        raise KonfigFehler(f)
    return L
