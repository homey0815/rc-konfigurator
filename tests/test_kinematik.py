from pathlib import Path

import pytest

from rckonfig.bibliothek import Bibliothek
from rckonfig.fahrzeug import FahrzeugKonfig
from rckonfig.fahrzeug.konfig import aufloesen
from rckonfig.fahrzeug.layout import berechne_layout

WURZEL = Path(__file__).resolve().parents[1]


@pytest.fixture(scope="module")
def bib():
    return Bibliothek.laden(WURZEL)


def layout(bib, **kw):
    return berechne_layout(aufloesen(FahrzeugKonfig.model_validate(kw), bib))


@pytest.mark.parametrize("massstab", ["1:10", "1:16"])
def test_bump_steer_klein(bib, massstab):
    L = layout(bib, massstab=massstab)
    assert L.kinematik.bump_steer_max < 0.6


@pytest.mark.parametrize("ziel", [-0.5, -1.0, -1.5])
def test_sturzaenderung_wird_getroffen(bib, ziel):
    L = layout(bib, fahrwerk={"sturz_aenderung": ziel})
    mitte = next(w for z, w in L.sturz_optionen if abs(z - L.z_sturz) < 1e-6)
    assert mitte == pytest.approx(ziel, abs=0.15)
    # unteres Loch gibt mehr negativen Sturz als das obere
    werte = [w for _, w in L.sturz_optionen]
    assert werte == sorted(werte)


def test_federweg_und_uebersetzung_plausibel(bib):
    km = layout(bib).kinematik
    assert km.ein_nutz > 2 and km.aus_nutz > 2
    assert 0.2 < km.uebersetzung < 1.2
    # Sturz wird beim Einfedern negativer
    ein = [p for p in km.kurve if p.federweg > 1]
    assert all(p.sturz < 0 for p in ein)


def test_geradeaus_kein_sturz_keine_vorspur(bib):
    km = layout(bib).kinematik
    mitte = min(km.kurve, key=lambda p: abs(p.federweg))
    assert abs(mitte.federweg) < 0.6
    assert abs(mitte.vorspur) < 0.05


@pytest.mark.parametrize("massstab, minimum", [("1:10", 0.5), ("1:16", 0.42)])
def test_daempfer_vor_achsschenkel_gibt_gute_uebersetzung(bib, massstab, minimum):
    L = layout(bib, massstab=massstab)
    assert L.kinematik.uebersetzung >= minimum
    # Dämpfer steht vor dem Achsschenkel und die Brücke hat einen gekröpften Ausleger davor
    assert L.x_s_off > L.k_x + L.daempfer.koerper_d / 2
    assert L.turm_x_ohr0 >= L.x_s_off + L.daempfer.koerper_d / 2


def test_spannrolle_allrad(bib):
    L = layout(bib, antrieb="allrad_riemen", radstand=258.5)
    assert 0 <= L.riemen_v_abweichung
    assert L.sp_h <= L.sp_hmax
    assert not any("Überlänge" in h for h in L.hinweise)
    # Standardradstand: Hinweis mit Radstand-Vorschlag
    L2 = layout(bib, antrieb="allrad_riemen")
    if L2.sp_h > L2.sp_hmax:
        assert any("Radstand auf ca." in h for h in L2.hinweise)
