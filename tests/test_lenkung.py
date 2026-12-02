import math

import pytest

from rckonfig.fahrzeug.lenkung import (
    ackermann_ideal_aussen, auslegen, geometrie_fuer_ackermann, lenkwinkel,
)

GEO = dict(x_k=128.5, y_k=61.5, x_s=109.5, y_s=32.0, radstand=257.0)


def test_geradeaus_ist_null():
    g, _ = geometrie_fuer_ackermann(**GEO, soll_prozent=100, einschlag=30)
    l, r = lenkwinkel(g, 0.0)
    assert l == pytest.approx(0, abs=0.05) and r == pytest.approx(0, abs=0.05)


def test_links_rechts_symmetrisch():
    g, _ = geometrie_fuer_ackermann(**GEO, soll_prozent=100, einschlag=30)
    l1, r1 = lenkwinkel(g, 5.0)
    l2, r2 = lenkwinkel(g, -5.0)
    assert l1 == pytest.approx(-r2, abs=0.01) and r1 == pytest.approx(-l2, abs=0.01)


@pytest.mark.parametrize("soll", [40, 70, 100, 120])
def test_ackermann_wird_getroffen(soll):
    _, e = geometrie_fuer_ackermann(**GEO, soll_prozent=soll, einschlag=30)
    assert e.ackermann == pytest.approx(soll, abs=2)
    assert e.innen == pytest.approx(30, abs=0.2)


def test_mehr_ackermann_heisst_weniger_aussenwinkel():
    _, wenig = geometrie_fuer_ackermann(**GEO, soll_prozent=40, einschlag=30)
    _, viel = geometrie_fuer_ackermann(**GEO, soll_prozent=110, einschlag=30)
    assert viel.aussen < wenig.aussen


def test_ideale_ackermann_formel():
    # cot(außen) − cot(innen) = Spurweite / Radstand
    aussen = ackermann_ideal_aussen(30, 123, 257)
    assert 1 / math.tan(math.radians(aussen)) - 1 / math.tan(math.radians(30)) == pytest.approx(123 / 257)


def test_zu_kleiner_weg_wird_gemeldet():
    g, _ = geometrie_fuer_ackermann(**GEO, soll_prozent=100, einschlag=30)
    e = auslegen(g, 30, max_weg=3.0)
    assert e.innen < 30 and e.hinweise
