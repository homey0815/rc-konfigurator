from pathlib import Path

import pytest

from rckonfig.bibliothek import Bibliothek
from rckonfig.fahrzeug import FahrzeugKonfig, KonfigFehler, baue_fahrzeug
from rckonfig.ui.dienste import Dienste

WURZEL = Path(__file__).resolve().parents[1]


@pytest.fixture(scope="module")
def bib():
    return Bibliothek.laden(WURZEL)


KOMBINATIONEN = [
    {},
    {"antrieb": "allrad_riemen"},
    {"bezug": {"reifen": "drucken", "felgen": "drucken"}},
    {"bezug": {"reifen": "drucken", "felgen": "kaufen", "riemenscheibe": "kaufen"}},
    {"antrieb": "allrad_riemen", "bezug": {"felgen": "kaufen", "karosseriehalter": "ohne"}},
    {"kaufteile": {"akku": "generisch-2s-shorty-4000", "motor": "generisch-540-brushed"}},
    {"massstab": "1:16"},
    {"massstab": "1:16", "antrieb": "allrad_riemen", "bezug": {"reifen": "drucken"}},
    {"massstab": "1:16", "bezug": {"felgen": "kaufen", "riemenscheibe": "kaufen"}},
    {"lenkung": {"einschlag": 35, "ackermann": 60}},
]


@pytest.mark.parametrize("daten", KOMBINATIONEN, ids=lambda d: str(d) or "standard")
def test_kombination_baut_ohne_kollision(bib, daten):
    e = baue_fahrzeug(FahrzeugKonfig.model_validate(daten), bib)
    assert not [h for h in e.hinweise if h.startswith("Kollision")], e.hinweise
    for d in e.druckteile:
        assert d.druck.is_valid, d.id
        assert len(d.druck.solids()) == 1, f"{d.id} besteht aus mehreren Körpern"
        assert d.bett_ok, d.id
        assert d.druck.bounding_box().min.Z == pytest.approx(0, abs=0.01), f"{d.id} liegt nicht auf dem Bett"


def test_bezug_steuert_teileliste(bib):
    gedruckt = baue_fahrzeug(FahrzeugKonfig(bezug={"reifen": "drucken"}), bib)
    gekauft = baue_fahrzeug(FahrzeugKonfig(bezug={"reifen": "kaufen"}), bib)
    assert "reifen-tpu" in {d.id for d in gedruckt.druckteile}
    assert "reifen-tpu" not in {d.id for d in gekauft.druckteile}
    assert any(p.bezeichnung.startswith("Reifen") for p in gekauft.kaufliste)
    assert not any(p.bezeichnung.startswith("Reifen") for p in gedruckt.kaufliste)


def test_allrad_hat_zwei_differentiale_und_riemen(bib):
    e = baue_fahrzeug(FahrzeugKonfig(antrieb="allrad_riemen"), bib)
    diff = next(p for p in e.kaufliste if p.bezeichnung.startswith("Differential"))
    assert diff.menge == 2
    assert "Riemen vorn" in e.kennwerte


def test_lange_platte_wird_geteilt(bib):
    e = baue_fahrzeug(FahrzeugKonfig(massstab="1:10"), bib)
    ids = {d.id for d in e.druckteile}
    assert {"chassisplatte-vorn", "chassisplatte-hinten", "plattenverbinder"} <= ids
    e16 = baue_fahrzeug(FahrzeugKonfig(massstab="1:16"), bib)
    assert "chassisplatte" in {d.id for d in e16.druckteile}


@pytest.mark.parametrize(
    "daten, text",
    [
        ({"antrieb": "allrad_kardan"}, "Planung"),
        ({"kaufteile": {"ritzel": "generisch-m05-15z-2-3mm"}}, "Ritzel"),
        ({"spur": 120}, "Spur"),
        ({"bezug": {"daempfer": "drucken"}}, "Planung"),
        ({"massstab": "1:7"}, "Maßstab"),
    ],
)
def test_unmoegliches_wird_erklaert(bib, daten, text):
    with pytest.raises(KonfigFehler) as e:
        baue_fahrzeug(FahrzeugKonfig.model_validate(daten), bib)
    assert any(text in g for g in e.value.gruende), e.value.gruende


def test_dienste_berechnen_und_export(tmp_path):
    d = Dienste(WURZEL)
    r = d.berechnen({"massstab": "1:16"})
    assert r["ok"], r
    assert d.mesh(r["schluessel"])
    assert {v["art"] for v in r["vorschau"]} == {"druck", "kauf"}
    e = d.exportieren({"konfig": {"massstab": "1:16"}, "auswahl": ["querlenker-a", "felge"],
                       "formate": ["3mf", "sammel"], "ziel": str(tmp_path / "aus")})
    assert e["ok"]
    namen = set(e["dateien"])
    assert {"querlenker-a_2x.3mf", "felge_4x.3mf", "stueckliste.md", "stueckliste.csv", "projekt.yaml"} <= namen
    assert not any(n.startswith("chassisplatte") for n in namen)


def test_dienste_melden_fehler_statt_absturz():
    r = Dienste(WURZEL).berechnen({"antrieb": "allrad_kardan"})
    assert r["ok"] is False and r["fehler"]


def test_lenkung_kennwerte_und_teile(bib):
    e = baue_fahrzeug(FahrzeugKonfig(lenkung={"einschlag": 32, "ackermann": 80}), bib)
    ids = {d.id: d for d in e.druckteile}
    assert ids["lenkfuehrung"].menge == 2 and ids["lenkschieber"].menge == 2
    assert e.kennwerte["Lenkeinschlag innen / außen"].startswith("32°")
    assert e.kennwerte["Ackermann (bei 20°)"] in {"78 %", "79 %", "80 %", "81 %", "82 %"}
    assert any("Servo-Saver" in p.bezeichnung for p in e.kaufliste)
    assert any(p.bezeichnung.startswith("Spurstange vorn") for p in e.kaufliste)


def test_anschlag_beim_einlenken_wird_erkannt(bib):
    """Ein Klotz neben dem Vorderrad muss als Anschlag gemeldet werden."""
    from rckonfig.fahrzeug.aufbau import Druckteil, _einlenken
    from rckonfig.geo import quader

    e = baue_fahrzeug(FahrzeugKonfig(), bib)
    L = e.layout
    klotz = quader(L.x_v + L.R + 2, L.x_v + L.R + 12, L.spur / 2 - 20, L.spur / 2 - 5, 0, 40)
    hindernis = Druckteil(id="klotz", name="Klotz", baugruppe="test", druck=klotz, instanzen=[klotz])
    meldungen = _einlenken(L, e.druckteile + [hindernis], [])
    assert any("Klotz" in m for m in meldungen), meldungen



def test_schwerpunkt_kennwerte(bib):
    e = baue_fahrzeug(FahrzeugKonfig(), bib)
    vorn, hinten = (int(x) for x in e.kennwerte["Gewichtsverteilung vorn : hinten"].split(" : "))
    assert vorn + hinten == 100 and 30 < vorn < 70
    assert float(e.kennwerte["Schwerpunkthöhe"].split()[0]) < 40


@pytest.mark.parametrize("daten", [{}, {"antrieb": "allrad_riemen", "bezug": {"reifen": "drucken"}},
                                   {"massstab": "1:16", "bezug": {"karosseriehalter": "ohne"}}])
def test_montage_deckt_alle_teile_ab(daten):
    from rckonfig.fahrzeug.montage import passt

    r = Dienste(WURZEL).berechnen(daten)
    assert r["ok"]
    for v in r["vorschau"]:
        assert any(passt(v["id"], e) for m in r["montage"] for e in m["teile"]), v["id"]
    assert r["montage"][-1]["titel"] == "Einstellen"


def test_druckempfehlung_fuer_jedes_teil(bib):
    e = baue_fahrzeug(FahrzeugKonfig(bezug={"reifen": "drucken"}), bib)
    for d in e.druckteile:
        assert d.empfehlung is not None
    tpu = next(d for d in e.druckteile if d.id == "reifen-tpu")
    assert tpu.empfehlung.material.startswith("TPU")
    arm = next(d for d in e.druckteile if d.id == "querlenker-a")
    assert arm.empfehlung.fuellung == 100
