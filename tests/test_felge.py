from pathlib import Path

import pytest
import yaml

from rckonfig.bibliothek import Bibliothek
from rckonfig.generatoren import FelgenKonfig, erzeuge_toleranztest, felge_aus_bibliothek

WURZEL = Path(__file__).resolve().parents[1]


@pytest.fixture(scope="module")
def bib():
    return Bibliothek.laden(WURZEL)


def konfig(**kw):
    basis = dict(
        reifen="generisch-tourenwagen-26mm-gummi",
        mitnehmer="generisch-sechskant-12mm-5mm",
        druckprofil="x2d-petg-04",
    )
    basis.update(kw)
    return FelgenKonfig.model_validate(basis)


@pytest.mark.parametrize(
    "design",
    [
        {"typ": "speichen"},
        {"typ": "speichen", "anzahl": 10, "breite": 2.4, "breite_aussen": 3.6},
        {"typ": "lochscheibe"},
        {"typ": "vollscheibe"},
    ],
)
def test_designs_ergeben_einen_gueltigen_koerper(bib, design):
    e = felge_aus_bibliothek(konfig(design=design), bib)
    assert e.teil.is_valid
    assert len(e.teil.solids()) == 1


def test_masse_folgen_aus_dem_reifen(bib):
    e = felge_aus_bibliothek(konfig(), bib)
    bb = e.teil.bounding_box()
    reifen = bib.teile["reifen"]["generisch-tourenwagen-26mm-gummi"]
    assert bb.size.Z == pytest.approx(reifen.breite, abs=0.01)
    assert bb.size.X == pytest.approx(reifen.innendurchmesser + 2 * 1.2, abs=0.05)
    assert bb.min.Z == pytest.approx(0, abs=0.01), "Außenseite muss auf dem Druckbett liegen"


def test_einpresstiefe_verschiebt_anlageflaeche(bib):
    a = felge_aus_bibliothek(konfig(einpresstiefe=0), bib).kennwerte
    b = felge_aus_bibliothek(konfig(einpresstiefe=3), bib).kennwerte
    assert a["anlageflaeche_ab_aussenseite_mm"] - b["anlageflaeche_ab_aussenseite_mm"] == pytest.approx(3)


def test_zu_grosse_einpresstiefe_wird_abgelehnt(bib):
    with pytest.raises(ValueError, match="Einpresstiefe"):
        felge_aus_bibliothek(konfig(einpresstiefe=12), bib)


def test_zu_viele_speichen_werden_abgelehnt(bib):
    with pytest.raises(ValueError, match="Speichen"):
        felge_aus_bibliothek(konfig(design={"typ": "speichen", "anzahl": 20, "breite": 6}), bib)


def test_passungen_kommen_aus_dem_profil(bib):
    e = felge_aus_bibliothek(konfig(), bib)
    profil = bib.profile["x2d-petg-04"]
    assert e.kennwerte["sechskant_tasche_sw_mm"] == pytest.approx(12 + profil.spiel_sechskant)


def test_beispielkonfigurationen_laufen(bib):
    for datei in (WURZEL / "konfigurationen").glob("felge_*.yaml"):
        k = FelgenKonfig.model_validate(yaml.safe_load(datei.read_text(encoding="utf-8")))
        assert felge_aus_bibliothek(k, bib).teil.is_valid, datei.name


def test_toleranztest(bib):
    teil = erzeuge_toleranztest(
        bib.teile["mitnehmer"]["generisch-sechskant-12mm-5mm"], bib.profile["x2d-petg-04"]
    )
    assert teil.is_valid
