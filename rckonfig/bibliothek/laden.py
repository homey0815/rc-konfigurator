"""Lädt und prüft die Kaufteil-Bibliothek und die Druckprofile.

Aufbau auf der Platte:
    bibliothek/<kategorie>/<id>.yaml   – ein Kaufteil pro Datei
    profile/<id>.yaml                  – ein Druckprofil pro Datei
Ordner, die mit '_' beginnen (z. B. _vorlagen), werden übersprungen.

Die Prüfung sammelt *alle* Fehler, statt beim ersten abzubrechen – wer ein
neues Teil beiträgt, soll alle Probleme auf einmal sehen.
"""

from __future__ import annotations

import json
import os
from dataclasses import dataclass, field
from pathlib import Path
from typing import TypeVar

import yaml
from pydantic import ValidationError

from .modelle import KATEGORIEN, ROLLEN, Druckprofil, Kaufteil, MassstabVorgabe

T = TypeVar("T", bound=Kaufteil)


@dataclass
class Fehler:
    datei: Path
    meldung: str

    def __str__(self) -> str:
        return f"{self.datei}: {self.meldung}"


def finde_wurzel(start: Path | None = None) -> Path:
    """Projektwurzel = erster Ordner (aufwärts), der 'bibliothek/' enthält.

    Kann mit der Umgebungsvariable RCKONFIG_WURZEL überschrieben werden.
    """
    if env := os.environ.get("RCKONFIG_WURZEL"):
        return Path(env).resolve()
    pfad = (start or Path.cwd()).resolve()
    for kandidat in [pfad, *pfad.parents]:
        if (kandidat / "bibliothek").is_dir():
            return kandidat
    # Fallback: Repository, in dem das Paket liegt (Entwicklungsinstallation)
    paket_wurzel = Path(__file__).resolve().parents[2]
    if (paket_wurzel / "bibliothek").is_dir():
        return paket_wurzel
    raise FileNotFoundError(
        "Kein Ordner 'bibliothek/' gefunden. Im Projektordner starten oder "
        "RCKONFIG_WURZEL setzen."
    )


def _yaml_lesen(datei: Path) -> dict:
    with datei.open(encoding="utf-8") as f:
        daten = yaml.safe_load(f)
    if not isinstance(daten, dict):
        raise ValueError("Datei enthält kein YAML-Objekt (Schlüssel: Wert)")
    return daten


def _pydantic_meldung(e: ValidationError) -> str:
    teile = []
    for fehler in e.errors():
        ort = ".".join(str(x) for x in fehler["loc"]) or "(Datei)"
        teile.append(f"{ort}: {fehler['msg']}")
    return "; ".join(teile)


@dataclass
class Bibliothek:
    wurzel: Path
    teile: dict[str, dict[str, Kaufteil]] = field(default_factory=dict)
    profile: dict[str, Druckprofil] = field(default_factory=dict)
    vorgaben: dict[str, MassstabVorgabe] = field(default_factory=dict)
    fehler: list[Fehler] = field(default_factory=list)

    # ------------------------------------------------------------------ Laden
    @classmethod
    def laden(cls, wurzel: Path | None = None) -> "Bibliothek":
        wurzel = wurzel or finde_wurzel()
        bib = cls(wurzel=wurzel)
        bib._kaufteile_laden()
        bib._profile_laden()
        bib._vorgaben_laden()
        bib._referenzen_pruefen()
        return bib

    def _kaufteile_laden(self) -> None:
        basis = self.wurzel / "bibliothek"
        for ordner in sorted(p for p in basis.iterdir() if p.is_dir()):
            if ordner.name.startswith("_"):
                continue
            modell = KATEGORIEN.get(ordner.name)
            if modell is None:
                self.fehler.append(
                    Fehler(ordner, f"Unbekannte Kategorie. Erlaubt: {', '.join(KATEGORIEN)}")
                )
                continue
            ablage = self.teile.setdefault(ordner.name, {})
            for datei in sorted(ordner.glob("*.y*ml")):
                try:
                    daten = _yaml_lesen(datei)
                    daten.setdefault("kategorie", ordner.name)
                    teil = modell.model_validate(daten)
                except ValidationError as e:
                    self.fehler.append(Fehler(datei, _pydantic_meldung(e)))
                    continue
                except Exception as e:  # YAML-Syntax usw.
                    self.fehler.append(Fehler(datei, str(e)))
                    continue
                if teil.id != datei.stem:
                    self.fehler.append(
                        Fehler(datei, f"id '{teil.id}' passt nicht zum Dateinamen '{datei.stem}'")
                    )
                    continue
                if teil.kategorie != ordner.name:
                    self.fehler.append(
                        Fehler(datei, f"kategorie '{teil.kategorie}' liegt im Ordner '{ordner.name}'")
                    )
                    continue
                if teil.id in ablage:
                    self.fehler.append(Fehler(datei, f"id '{teil.id}' doppelt vergeben"))
                    continue
                ablage[teil.id] = teil

    def _profile_laden(self) -> None:
        ordner = self.wurzel / "profile"
        if not ordner.is_dir():
            return
        for datei in sorted(ordner.glob("*.y*ml")):
            try:
                profil = Druckprofil.model_validate(_yaml_lesen(datei))
            except ValidationError as e:
                self.fehler.append(Fehler(datei, _pydantic_meldung(e)))
                continue
            except Exception as e:
                self.fehler.append(Fehler(datei, str(e)))
                continue
            if profil.id != datei.stem:
                self.fehler.append(
                    Fehler(datei, f"id '{profil.id}' passt nicht zum Dateinamen '{datei.stem}'")
                )
                continue
            self.profile[profil.id] = profil

    def _vorgaben_laden(self) -> None:
        ordner = self.wurzel / "vorgaben"
        if not ordner.is_dir():
            return
        for datei in sorted(ordner.glob("*.y*ml")):
            try:
                v = MassstabVorgabe.model_validate(_yaml_lesen(datei))
            except ValidationError as e:
                self.fehler.append(Fehler(datei, _pydantic_meldung(e)))
                continue
            except Exception as e:
                self.fehler.append(Fehler(datei, str(e)))
                continue
            if v.schluessel != datei.stem:
                self.fehler.append(Fehler(datei, f"Dateiname muss '{v.schluessel}.yaml' sein"))
                continue
            for rolle, teil_id in v.kaufteile.items():
                kat = ROLLEN.get(rolle)
                if kat is None:
                    self.fehler.append(Fehler(datei, f"Unbekannte Rolle '{rolle}'"))
                elif teil_id not in self.teile.get(kat, {}):
                    self.fehler.append(
                        Fehler(datei, f"Vorauswahl {rolle}: '{teil_id}' fehlt in bibliothek/{kat}")
                    )
            self.vorgaben[v.massstab] = v

    def _referenzen_pruefen(self) -> None:
        for kat, teile in self.teile.items():
            for teil in list(teile.values()):
                for feld, ziel in type(teil).REFERENZEN.items():
                    wert = getattr(teil, feld)
                    if wert not in self.teile.get(ziel, {}):
                        datei = self.wurzel / "bibliothek" / kat / f"{teil.id}.yaml"
                        self.fehler.append(
                            Fehler(datei, f"{feld}: '{wert}' fehlt in bibliothek/{ziel}")
                        )

    # --------------------------------------------------------------- Zugriff
    def fuer_massstab(self, kategorie: str, massstab: str | None) -> list[Kaufteil]:
        teile = list(self.teile.get(kategorie, {}).values())
        if massstab:
            teile = [t for t in teile if massstab in t.massstab]
        return teile

    def vorgabe(self, massstab: str) -> MassstabVorgabe:
        try:
            return self.vorgaben[massstab]
        except KeyError:
            raise KeyError(
                f"Keine Vorgabe für Maßstab {massstab}. Vorhanden: {', '.join(self.vorgaben)}"
            ) from None

    def teil(self, kategorie: str, teil_id: str, typ: type[T] | None = None) -> T:
        try:
            teil = self.teile[kategorie][teil_id]
        except KeyError:
            vorhanden = ", ".join(sorted(self.teile.get(kategorie, {}))) or "–"
            raise KeyError(
                f"{kategorie} '{teil_id}' nicht in der Bibliothek. Vorhanden: {vorhanden}"
            ) from None
        if typ is not None and not isinstance(teil, typ):
            raise TypeError(f"{teil_id} ist kein {typ.__name__}")
        return teil  # type: ignore[return-value]

    def profil(self, profil_id: str) -> Druckprofil:
        try:
            return self.profile[profil_id]
        except KeyError:
            vorhanden = ", ".join(sorted(self.profile)) or "–"
            raise KeyError(f"Druckprofil '{profil_id}' fehlt. Vorhanden: {vorhanden}") from None


def schemas_schreiben(ziel: Path) -> list[Path]:
    """JSON-Schemas für Editor-Validierung (VS Code YAML-Erweiterung) erzeugen."""
    ziel.mkdir(parents=True, exist_ok=True)
    geschrieben = []
    modelle: dict[str, type] = {
        **KATEGORIEN,
        "druckprofil": Druckprofil,
        "massstab": MassstabVorgabe,
    }
    for name, modell in modelle.items():
        schema = modell.model_json_schema()
        schema["$schema"] = "http://json-schema.org/draft-07/schema#"
        datei = ziel / f"{name}.schema.json"
        datei.write_text(json.dumps(schema, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        geschrieben.append(datei)
    return geschrieben
