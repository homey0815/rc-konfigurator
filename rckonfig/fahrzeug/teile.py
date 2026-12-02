"""Generatoren für die Chassis-Druckteile, in Fahrzeugkoordinaten.

Jede Funktion baut die Referenzinstanz (bei Fahrwerksteilen: vorn links) und
gibt die Bohrungen zurück, die dafür in der Chassisplatte nötig sind.
Alle Maße kommen aus dem Layout – hier stehen keine Fahrzeugmaße fest im Code.
"""

from __future__ import annotations

import math

from build123d import Axis, Part, Polygon, Pos, extrude, fillet

from ..geo import quader, zyl_x, zyl_y, zyl_z
from .layout import Layout, gewinde_d

Punkt = tuple[float, float]


def _kern(L: Layout) -> float:
    return L.kern_d / 2


def _stiftloch(L: Layout) -> float:
    return (L.stift + L.spiel) / 2


# --------------------------------------------------------------------- Bulkhead
def bulkhead_wange(L: Layout) -> tuple[Part, list[Punkt]]:
    """Linke Wange der Vorderachse. Trägt Diff-Lager und Querlenker-Laschen.

    Symmetrisch in X, deshalb sind alle vier Wangen dasselbe Teil.
    """
    s, x = L.s, L.x_v
    dx = L.Db / 2
    y_aussen = L.Wb / 2
    wange = quader(x - dx, x + dx, L.w0, y_aussen, L.z1, L.z_bt)

    # Querlenker-Laschen (zwei Gabeln mit Stiftbohrung in X)
    z_lasche = L.z_l + L.r_t + 1.5 * s
    y_lasche = L.y_i + L.r_t + 2 * s
    for x0, x1 in ((x - dx, x - L.a_rohr / 2), (x + L.a_rohr / 2, x + dx)):
        wange += quader(x0, x1, y_aussen - 1, y_lasche, L.z1, z_lasche)
    wange -= zyl_x(x - dx - 1, x + dx + 1, L.y_i, L.z_l, _stiftloch(L))

    # Diff-Lager: Sitz von außen, Durchgang für den Abtrieb
    dl = L.diff_lager
    wange -= zyl_y(x, y_aussen - dl.breite, y_aussen + 1, L.z_a, (dl.aussen + L.spiel) / 2)
    wange -= zyl_y(x, L.w0 - 1, y_aussen, L.z_a, dl.aussen / 2 - 1 * s)

    # Schrauben: unten in die Platte, oben für die Brücke, vorn/hinten für die Dämpferbrücke
    y_m = (L.w0 + y_aussen) / 2
    loecher = []
    for xs in (x - dx + 3.5 * s, x + dx - 3.5 * s):
        wange -= zyl_z(xs, y_m, L.z1 - 1, L.z1 + 8 * s, _kern(L))
        wange -= zyl_z(xs, y_m, L.z_bt - 8 * s, L.z_bt + 1, _kern(L))
        loecher.append((xs, y_m))
    # Dämpferbrücke – beidseitig gebohrt, damit alle vier Wangen dasselbe Teil sind
    z_t = L.z_bt - 6 * s
    wange -= zyl_x(x - dx - 1, x - dx + 6 * s, y_m, z_t, _kern(L))
    wange -= zyl_x(x + dx - 6 * s, x + dx + 1, y_m, z_t, _kern(L))
    return wange, loecher


def bulkhead_bruecke(L: Layout) -> Part:
    s, x, dx = L.s, L.x_v, L.Db / 2
    br = quader(x - dx, x + dx, -L.Wb / 2, L.Wb / 2, L.z_bt, L.z_bt + L.bruecke_t)
    y_m = (L.w0 + L.Wb / 2) / 2
    for xs in (x - dx + 3.5 * s, x + dx - 3.5 * s):
        for ys in (y_m, -y_m):
            br -= zyl_z(xs, ys, L.z_bt - 1, L.z_bt + L.bruecke_t + 1, L.durch_d / 2)
    # Gewichtsersparnis über dem Diff
    br -= quader(x - dx + 7 * s, x + dx - 7 * s, -L.w0 + 3 * s, L.w0 - 3 * s, L.z_bt - 1, L.z_bt + 10)
    return br


# --------------------------------------------------------------------- Dämpferbrücke
def daempferbruecke(L: Layout) -> Part:
    """Vordere Dämpferbrücke: unten an den Bulkhead-Wangen verschraubt, oben unter 45° nach vorn
    gekröpft. Die Dämpfer hängen an der Rückseite des Auslegers – vor den Achsschenkeln."""
    s = L.s
    x0 = L.x_v + L.Db / 2
    x1 = x0 + L.turm_t
    xo0, xo1 = L.x_v + L.turm_x_ohr0, L.x_v + L.turm_x_ohr1
    zk = L.z_kroepfung
    z_ohr = zk + (xo0 - x0)
    yu = L.turm_y_unten
    yb = L.y_s + 6 * s
    unten = quader(x0, x1, -yu, yu, L.z_l + L.r_t + 2 * s, zk + 0.01)
    schraeg = Pos(0, yu, 0) * extrude(
        Polygon((x0, zk), (x1, zk), (xo1, z_ohr), (xo0, z_ohr), align=None).rotate(Axis.X, 90),
        amount=2 * yu,
        dir=(0, -1, 0),
    )
    ohr = quader(xo0, xo1, -yb, yb, z_ohr - 0.01, L.z_turm_top)
    turm = unten + schraeg + ohr
    # Freiraum für das Differential (ragt vorn/hinten über die Wangen hinaus)
    turm -= quader(x0 - 1, x1 + 1, -L.w0, L.w0, L.z1, L.z_a + L.r_c + 1 * s)
    # Fenster zur Gewichtsersparnis
    fz0, fz1 = L.z_bt + 3 * s, zk - 4 * s
    if fz1 - fz0 > 6 * s:
        turm -= quader(x0 - 1, x1 + 1, -(L.Wb / 2 - 8 * s), L.Wb / 2 - 8 * s, fz0, fz1)
    y_m = (L.w0 + L.Wb / 2) / 2
    for sy in (1, -1):
        turm -= zyl_x(x0 - 1, x1 + 1, sy * y_m, L.z_bt - 6 * s, L.durch_d / 2)  # an die Wangen
        turm -= zyl_x(xo0 - 1, xo1 + 1, sy * L.y_s, L.z_sh, _kern(L))  # Dämpfer oben
        for z_st in L.sturz_loecher:  # Sturzstange, drei Höhen
            turm -= zyl_x(x0 - 1, x1 + 1, sy * L.sturz_y, z_st, _kern(L))
        for z in L.pfosten_z:
            turm -= zyl_x(xo0 - 1, xo1 + 1, sy * L.y_pfosten, z, L.durch_d / 2)
    return turm


# --------------------------------------------------------------------- Querlenker
def querlenker(L: Layout) -> Part:
    s, x = L.s, L.x_v
    xl = x + L.x_s_off - 3.5 * s  # Lasche für den Dämpferfuß (Auge sitzt davor)
    z_u = L.z_l - L.ta / 2
    rohr_l = L.a_rohr - 0.6
    rohr = zyl_x(x - rohr_l / 2, x + rohr_l / 2, L.y_i, L.z_l, L.r_t)
    platte = Pos(0, 0, z_u) * extrude(
        Polygon(
            (x - rohr_l / 2, L.y_i),
            (x + rohr_l / 2, L.y_i),
            (xl + 1.5 * s, L.y_s - 3 * s),
            (xl + 1.5 * s, L.y_s + 3 * s),
            (x + L.r_t, L.y_o),
            (x - L.r_t, L.y_o),
            align=None,
        ),
        amount=L.ta,
        dir=(0, 0, 1),
    )
    auge = zyl_z(x, L.y_o, L.z_l - L.hb, L.z_l + L.hb, L.r_t)
    lasche = quader(xl - 1.5 * s, xl + 1.5 * s, L.y_s - 3 * s, L.y_s + 3 * s, L.z_l, L.z_l + 9 * s)
    arm = rohr + platte + auge + lasche
    arm -= zyl_x(x - rohr_l, x + rohr_l, L.y_i, L.z_l, _stiftloch(L))
    arm -= zyl_z(x, L.y_o, L.z_l - L.hb - 1, L.z_l + L.hb + 1, _stiftloch(L))
    arm -= zyl_x(xl - 3 * s, xl + 3 * s, L.y_s, L.z_ls, _kern(L))
    # Gewichtsersparnis
    y_a, y_b = L.y_i + L.r_t + 3 * s, L.y_s - 3 * s - 2 * s
    if y_b - y_a > 4 * s:
        breite_a = rohr_l / 2 - 3 * s
        arm -= Pos(0, 0, z_u - 1) * extrude(
            Polygon(
                (x - breite_a, y_a), (x + breite_a, y_a),
                (x + 2 * s, y_b), (x - 2 * s, y_b), align=None,
            ),
            amount=L.ta + 2,
            dir=(0, 0, 1),
        )
    return arm


# --------------------------------------------------------------------- Achsschenkel
def achsschenkel(L: Layout) -> Part:
    """Achsschenkel vorn links ("A"). Hinten rechts ist dasselbe Teil um 180° gedreht.

    Oben ein Block mit den beiden Radlagern (sitzt teilweise in der Felge), unten
    eine Gabel um das Querlenkerauge, innen neben dem Rad.
    """
    s, x = L.s, L.x_v
    kx = L.k_x
    y_in = L.y_k_koerper
    y_gabel_aussen = L.y_o + L.r_t + 3 * s
    oben = quader(x - kx, x + kx, y_in, L.y_k_out, L.z_ohr_o, L.z_top_k)
    ohr = quader(x - kx, x + kx, L.y_o - L.r_t - 1 * s, y_gabel_aussen, L.z_ohr_u0, L.z_ohr_u0 + L.ohr_t)
    wand = quader(x - kx, x + kx, L.y_o + L.r_t + 0.5 * s, y_gabel_aussen, L.z_ohr_u0, L.z_ohr_o)
    ks = oben + ohr + wand + lenkhebel(L)
    # Achsschenkelstift (vertikal) und Kugelkopf oben auf derselben Achse
    ks -= zyl_z(x, L.y_o, L.z_ohr_u0 - 1, L.z_ohr_o + 6 * s, _stiftloch(L))
    ks -= zyl_z(x, L.y_o, L.z_top_k - 8 * s, L.z_top_k + 1, _kern(L))
    hx, hy = L.lenkhebel
    ks -= zyl_z(hx, hy, L.z_hebel_kugel - 9 * s, L.z_hebel_kugel - 3 * s + 1, _kern(L))
    # Radlager von beiden Seiten, innen Freiraum für das Antriebswellengelenk
    rl = L.rl
    ks -= zyl_y(x, y_in - 1, L.y_k_out + 1, L.z_a, rl.innen / 2 + 0.5 * s)
    if L.y_k_in > y_in:
        ks -= zyl_y(x, y_in - 1, L.y_k_in, L.z_a, rl.aussen / 2 - 0.8 * s)
    ks -= zyl_y(x, L.y_k_in - 0.01, L.y_k_in + rl.breite, L.z_a, (rl.aussen + L.spiel) / 2)
    ks -= zyl_y(x, L.y_k_out - rl.breite, L.y_k_out + 1, L.z_a, (rl.aussen + L.spiel) / 2)
    return ks


def lenkhebel(L: Layout) -> Part:
    """Lenkhebel als Steg vom Achsschenkelstift zum Kugelkopf, auf Höhe des Lenkschiebers.

    Beginnt etwas neben dem Stift, damit der Kugelkopf der Sturzstange frei bleibt;
    darunter eine Wand bis auf den Achsschenkel, falls der Hebel höher liegt.
    """
    s = L.s
    kx, ky = L.x_v, L.y_o
    hx, hy = L.lenkhebel
    dx, dy = hx - kx, hy - ky
    laenge = math.hypot(dx, dy)
    ux, uy = dx / laenge, dy / laenge
    nx, ny = -uy, ux
    b = 3 * s
    start = 4.5 * s

    def steg(von, bis, z0, z1):
        p0 = (kx + ux * von, ky + uy * von)
        p1 = (kx + ux * bis, ky + uy * bis)
        ecken = [
            (p0[0] + nx * b, p0[1] + ny * b), (p1[0] + nx * b, p1[1] + ny * b),
            (p1[0] - nx * b, p1[1] - ny * b), (p0[0] - nx * b, p0[1] - ny * b),
        ]
        return Pos(0, 0, z0) * extrude(Polygon(*ecken, align=None), amount=z1 - z0, dir=(0, 0, 1))

    z_oben = L.z_hebel_kugel - 3 * s  # Kugelkopf sitzt oben auf dem Hebel
    hebel = steg(start, laenge + 3 * s, z_oben - 4 * s, z_oben)
    # Stütze nur über dem Achsschenkel; der Hebel selbst kragt aus und läuft über die Lenkführung
    z_unten = L.z_top_k - 4 * s
    if z_oben - 4 * s > z_unten:
        hebel += steg(start, min(laenge, L.k_x + 2 * s), z_unten, z_oben)
    return hebel


# --------------------------------------------------------------------- Lenkung
def lenkfuehrung(L: Layout) -> tuple[Part, list[Punkt]]:
    """Querliegender Kanal für den Lenkschieber.

    Der Körper deckt den Schieber auf ganzer Breite ab; die Kugelköpfe ragen durch
    Langlöcher im Deckel. Die Beine stehen außen an den Enden – dort laufen weder
    Riemen noch steht das Differential im Weg.
    """
    s = L.s
    x = L.lk_x
    st = L.schieber_t
    z0 = L.z_s - st / 2 - 0.3 - L.lf_wand
    z1 = L.z_s + st / 2 + 0.3 + L.lf_wand
    koerper = quader(x - L.lf_xh, x + L.lf_xh, -L.lf_hb, L.lf_hb, z0, z1)
    loecher = []
    for sy in (1, -1):
        koerper += quader(x - L.lf_xh, x + L.lf_xh, sy * L.lf_bein0, sy * L.lf_hb, L.z1, z0)
    tunnel_x = st / 2 + 0.15 + L.spiel / 2
    tunnel_z = st / 2 + 0.3
    koerper -= quader(x - tunnel_x, x + tunnel_x, -L.lf_hb - 1, L.lf_hb + 1, L.z_s - tunnel_z, L.z_s + tunnel_z)
    # Langlöcher für die Kugelköpfe (Spurstangen beidseitig, Servostange rechts)
    r_k = 2.5 * s
    for y in (L.y_B, -L.y_B):
        koerper -= quader(x - r_k, x + r_k, y - L.u_max - r_k, y + L.u_max + r_k, L.z_s, z1 + 1)
    # Fixierstift (nur hinten benutzt): senkrecht durch Deckel und Schieber in der Mitte
    koerper -= zyl_z(x, 0, L.z_s, z1 + 1, L.durch_d / 2)
    for sy in (1, -1):
        ym = sy * (L.lf_bein0 + L.lf_hb) / 2
        koerper -= zyl_z(x, ym, L.z1 - 1, L.z1 + 6 * s, _kern(L))
        loecher.append((x, ym))
    return koerper, loecher


def lenkschieber(L: Layout) -> Part:
    s = L.s
    x, st = L.lk_x, L.schieber_t
    y_min = -L.y_B - 3 * s
    y_max = L.y_B + 3 * s
    sch = quader(x - st / 2, x + st / 2, y_min, y_max, L.z_s - st / 2, L.z_s + st / 2)
    # Kugelköpfe: Spurstangen links/rechts, Servostange außen rechts
    for y in (L.y_B, -L.y_B):
        sch -= zyl_z(x, y, L.z_s - st / 2 - 1, L.z_s + st / 2 + 1, _kern(L))
    sch -= zyl_z(x, 0, L.z_s - st / 2 - 1, L.z_s + st / 2 + 1, L.durch_d / 2)  # Fixierstift hinten
    return sch


# --------------------------------------------------------------------- Antrieb
def mittelwellenbock(L: Layout) -> tuple[Part, list[Punkt]]:
    s = L.s
    mwl = L.mwl
    x, xh = L.x_m, L.bock_xh
    bock = quader(x - xh, x + xh, L.bock_y0, L.bock_y1, L.z1, L.z_m)
    bock += zyl_y(x, L.bock_y0, L.bock_y1, L.z_m, xh)
    bock -= zyl_y(x, L.bock_y0 - 1, L.bock_y1 + 1, L.z_m, mwl.innen / 2 + 1 * s)
    bock -= zyl_y(x, L.bock_y0 - 1, L.bock_y0 + mwl.breite, L.z_m, (mwl.aussen + L.spiel) / 2)
    y_m = (L.bock_y0 + L.bock_y1) / 2
    loecher = []
    for xs in (x - xh + 2.5 * s, x + xh - 2.5 * s):
        bock -= zyl_z(xs, y_m, L.z1 - 1, L.z1 + 8 * s, _kern(L))
        loecher.append((xs, y_m))
    return bock, loecher


def spannrollenhalter(L: Layout) -> tuple[Part, list[Punkt]]:
    """Senkrechte Wange neben dem vorderen Riemen mit Langloch für die Spannrollenachse."""
    s = L.s
    x, y0 = L.sp_x, L.sp_y_wand
    y1 = y0 + L.sp_t
    xb = max(L.sp_r + 3 * s, 7 * s)
    z_top = L.sp_z_oben + 3.5 * s
    wand = quader(x - xb, x + xb, y0, y1, L.z1, z_top)
    fuss = quader(x - xb - 7 * s, x + xb + 7 * s, y0, y1 + 3 * s, L.z1, L.z1 + 3 * s)
    halter = wand + fuss
    # Langloch für die Achse (Schraube mit Mutter), unten bis zur größten Auslenkung
    r = (L.mwl.innen + L.spiel) / 2
    z_u, z_o = L.sp_z_unten, L.sp_z_oben
    halter -= zyl_y(x, y0 - 1, y1 + 1, z_u, r) + zyl_y(x, y0 - 1, y1 + 1, z_o, r)
    halter -= quader(x - r, x + r, y0 - 1, y1 + 1, z_u, z_o)
    loecher = []
    y_m = (y0 + y1 + 3 * s) / 2
    for xs in (x - xb - 3.5 * s, x + xb + 3.5 * s):
        halter -= zyl_z(xs, y_m, L.z1 - 1, L.z1 + 4 * s, _kern(L))
        loecher.append((xs, y_m))
    return halter, loecher


def getriebetraeger(L: Layout) -> tuple[Part, list[Punkt]]:
    s, mo, mwl = L.s, L.motor, L.mwl
    x_lo = L.x_mot - max(10 * s, mo.welle_d / 2 + 8 * s)
    x_hi = L.x_m + L.bock_xh
    z_hi = max(L.z_m + mo.lochabstand / 2 + 4 * s, L.z_m + mwl.aussen / 2 + 3 * s)
    fuss_t = min(3 * s, L.z_m - L.r_mot - L.z1 - 0.5)
    tr = quader(x_lo, x_hi, L.gt_y0, L.gt_y1, L.z1, z_hi)
    tr += quader(x_lo, x_hi, L.gt_y0, L.gt_y1 + 7 * s, L.z1, L.z1 + max(fuss_t, 1.5 * s))
    # Mittelwellenlager
    tr -= zyl_y(L.x_m, L.gt_y0 - 1, L.gt_y1 + 1, L.z_m, mwl.innen / 2 + 1 * s)
    tr -= zyl_y(L.x_m, L.gt_y0 - 1, L.gt_y0 + mwl.breite, L.z_m, (mwl.aussen + L.spiel) / 2)
    # Motor: Langloch für den Lagerbund und die Schrauben (Zahnflankenspiel einstellen)
    verstell = 2 * s
    r_bund = mo.welle_d / 2 + 4.5 * s
    r_schr = (gewinde_d(mo.loch_gewinde) + L.spiel + 0.2) / 2
    for r, dz in ((r_bund, 0.0), (r_schr, mo.lochabstand / 2), (r_schr, -mo.lochabstand / 2)):
        z = L.z_m + dz
        tr -= zyl_y(L.x_mot - verstell, L.gt_y0 - 1, L.gt_y1 + 1, z, r)
        tr -= zyl_y(L.x_mot + verstell, L.gt_y0 - 1, L.gt_y1 + 1, z, r)
        tr -= quader(L.x_mot - verstell, L.x_mot + verstell, L.gt_y0 - 1, L.gt_y1 + 1, z - r, z + r)
    y_f = L.gt_y1 + 3.5 * s
    loecher = []
    for xs in (x_lo + 4 * s, x_hi - 4 * s):
        tr -= zyl_z(xs, y_f, L.z1 - 1, L.z1 + 8 * s, _kern(L))
        loecher.append((xs, y_f))
    return tr, loecher


# --------------------------------------------------------------------- Halter
def servopfosten(L: Layout, x: float) -> tuple[Part, list[Punkt]]:
    s, sv = L.s, L.servo
    z_top = L.sv_z0 + sv.laschen_hoehe
    p = quader(x - L.post_xh, x + L.post_xh, L.sv_y0, L.sv_y1, L.z1, z_top)
    p -= zyl_z(x, (L.sv_y0 + L.sv_y1) / 2, z_top - 7 * s, z_top + 1, _kern(L))
    loecher = []
    for y in (L.sv_y0 + 3.5 * s, L.sv_y1 - 3.5 * s):
        p -= zyl_z(x, y, L.z1 - 1, L.z1 + 7 * s, _kern(L))
        loecher.append((x, y))
    return p, loecher


def akkuhalter(L: Layout, x0: float, x1: float) -> tuple[Part, list[Punkt]]:
    s, ak = L.s, L.akku
    h = min(12 * s, ak.hoehe * 0.7)
    teil = quader(x0, x1, L.ak_y0, L.ak_y1, L.z1, L.z1 + h)
    ym = (L.ak_y0 + L.ak_y1) / 2
    gurt = min(20 * s, ak.breite - 10 * s)
    teil -= quader(x0 - 1, x1 + 1, ym - gurt / 2, ym + gurt / 2, L.z1 + h - 5 * s, L.z1 + h - 2.5 * s)
    xm = (x0 + x1) / 2
    loecher = []
    for y in (L.ak_y0 + 4 * s, L.ak_y1 - 4 * s):
        teil -= zyl_z(xm, y, L.z1 - 1, L.z1 + 6 * s, _kern(L))
        loecher.append((xm, y))
    return teil, loecher


def karosseriepfosten(L: Layout) -> Part:
    """Pfosten vorn links, an die Vorderseite des Dämpferbrücken-Auslegers geschraubt."""
    s = L.s
    x0 = L.x_v + L.turm_x_ohr1
    y = L.y_pfosten
    z0 = min(L.pfosten_z) - 5 * s
    p = quader(x0, x0 + 6 * s, y - 3 * s, y + 3 * s, z0, L.karosserie_h)
    for z in L.pfosten_z:
        p -= zyl_x(x0 - 1, x0 + 7 * s, y, z, _kern(L))
    for i in range(3):
        z = L.karosserie_h - 4 * s - i * 6 * s
        if z > L.z_turm_top + 2 * s:
            p -= zyl_y(x0 + 3 * s, y - 4 * s, y + 4 * s, z, 1.0 * s + 0.2)
    return p


# --------------------------------------------------------------------- Platte
def chassisplatte(L: Layout, loecher: list[Punkt], bett: float) -> list[tuple[str, str, Part, bool]]:
    """Gibt (id, Name, Teil, umdrehen) zurück – ein- oder dreiteilig."""
    s = L.s
    platte = quader(L.plx0, L.plx1, -L.Wp / 2, L.Wp / 2, L.z0, L.z1)
    platte = fillet(platte.edges().filter_by(Axis.Z), radius=6 * s)
    for x, y in loecher:
        if L.plx0 < x < L.plx1 and abs(y) < L.Wp / 2:
            platte -= zyl_z(x, y, L.z0 - 1, L.z1 + 1, L.durch_d / 2)

    laenge = L.plx1 - L.plx0
    if laenge <= bett - 4:
        return [("chassisplatte", "Chassisplatte", platte, False)]

    # Teilen mit Verbinder in einer Tasche auf der Unterseite
    x_sp = (L.plx0 + L.plx1) / 2
    vx, vy, vt = 15 * s, L.Wp / 2 - 10 * s, L.t / 2
    tasche = quader(x_sp - vx - 0.2, x_sp + vx + 0.2, -vy - 0.2, vy + 0.2, L.z0 - 1, L.z0 + vt)
    platte -= tasche
    verbinder = quader(x_sp - vx, x_sp + vx, -vy, vy, L.z0, L.z0 + vt - 0.1)
    for xs in (x_sp - 9 * s, x_sp + 9 * s):
        for ys in (vy - 6 * s, -vy + 6 * s):
            loch = zyl_z(xs, ys, L.z0 - 1, L.z1 + 1, L.durch_d / 2)
            platte -= loch
            verbinder -= loch
    vorn = platte & quader(x_sp, L.plx1 + 1, -L.Wp, L.Wp, L.z0 - 1, L.z1 + 1)
    hinten = platte & quader(L.plx0 - 1, x_sp, -L.Wp, L.Wp, L.z0 - 1, L.z1 + 1)
    return [
        ("chassisplatte-vorn", "Chassisplatte vorn", vorn, True),
        ("chassisplatte-hinten", "Chassisplatte hinten", hinten, True),
        ("plattenverbinder", "Plattenverbinder", verbinder, False),
    ]
