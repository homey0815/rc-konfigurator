from pathlib import Path

import pytest
from pydantic import ValidationError

from rckonfig.bibliothek import Bibliothek, Reifen

WURZEL = Path(__file__).resolve().parents[1]


def test_bibliothek_fehlerfrei():
    bib = Bibliothek.laden(WURZEL)
    assert bib.fehler == [], "\n".join(map(str, bib.fehler))
    assert bib.teile["reifen"]
    assert bib.teile["mitnehmer"]
    assert bib.profile


def test_vorlagen_sind_gueltig():
    """Die Vorlagen müssen selbst gültig sein, sonst kopieren Beitragende Fehler."""
    import yaml

    from rckonfig.bibliothek import KATEGORIEN

    for datei in (WURZEL / "bibliothek" / "_vorlagen").glob("*.yaml"):
        daten = yaml.safe_load(datei.read_text(encoding="utf-8"))
        KATEGORIEN[datei.stem].model_validate(daten)


def test_tippfehler_im_feldnamen_faellt_auf():
    with pytest.raises(ValidationError):
        Reifen.model_validate(
            dict(
                id="x-y", name="Test", massstab=["1:10"], quelle="gemessen",
                befestigung="kleben", aussendurchmesser=64, breite=26,
                innendurchmesser=52, aussendurchmeser=1,
            )
        )


def test_unplausibler_reifen_faellt_auf():
    with pytest.raises(ValidationError):
        Reifen.model_validate(
            dict(
                id="x-y", name="Test", massstab=["1:10"], quelle="gemessen",
                befestigung="kleben", aussendurchmesser=50, breite=26, innendurchmesser=52,
            )
        )


def test_id_muss_dateinamen_entsprechen(tmp_path):
    (tmp_path / "bibliothek" / "reifen").mkdir(parents=True)
    (tmp_path / "bibliothek" / "reifen" / "falscher-name.yaml").write_text(
        "id: anderer-name\nname: Test Reifen\nmassstab: ['1:10']\nquelle: gemessen\n"
        "befestigung: kleben\naussendurchmesser: 64\nbreite: 26\ninnendurchmesser: 52\n",
        encoding="utf-8",
    )
    bib = Bibliothek.laden(tmp_path)
    assert len(bib.fehler) == 1
    assert "Dateinamen" in bib.fehler[0].meldung


def test_schemas_aktuell(tmp_path):
    """Die eingecheckten JSON-Schemas müssen zu den Modellen passen."""
    from rckonfig.bibliothek import schemas_schreiben

    for neu in schemas_schreiben(tmp_path):
        alt = WURZEL / "schema" / neu.name
        assert alt.exists(), f"{alt} fehlt – 'rckonfig bibliothek schema' ausführen"
        assert alt.read_text(encoding="utf-8") == neu.read_text(encoding="utf-8"), (
            f"{alt.name} veraltet – 'rckonfig bibliothek schema' ausführen"
        )
