"""Datenmodelle für Kaufteile und Druckprofile.

Jede Kategorie ist ein eigenes Pydantic-Modell. Neue Kategorien werden unten in
KATEGORIEN eingetragen – Loader, Prüfung und JSON-Schema-Export greifen dann
automatisch.

`extra="forbid"` ist bewusst gesetzt: Ein Tippfehler in einem Feldnamen
(z. B. `aussendurchmeser`) soll beim Prüfen auffallen und nicht still ignoriert
werden.
"""

from __future__ import annotations

from enum import Enum
from typing import Literal, Optional

from pydantic import BaseModel, ConfigDict, Field, model_validator

SCHEMA_VERSION = 1

ID_MUSTER = r"^[a-z0-9]+(-[a-z0-9]+)*$"
MASSSTAB_MUSTER = r"^1:[0-9]+$"


class Quelle(str, Enum):
    """Woher stammen die Maße? Wichtig, sobald andere Leute beitragen."""

    datenblatt = "datenblatt"  # vom Hersteller veröffentlicht
    gemessen = "gemessen"  # selbst am echten Teil gemessen
    richtwert = "richtwert"  # typischer Wert, vor dem Druck nachmessen


class _Basis(BaseModel):
    model_config = ConfigDict(extra="forbid", use_enum_values=True)


class Kaufteil(_Basis):
    """Gemeinsame Felder aller Kaufteile."""

    schema_version: Literal[1] = Field(1, description="Version des Datenformats")
    id: str = Field(
        ...,
        pattern=ID_MUSTER,
        description="Eindeutige Kennung, nur a-z, 0-9 und Bindestrich. Muss dem Dateinamen entsprechen.",
    )
    name: str = Field(..., min_length=3, description="Lesbarer Name")
    hersteller: str = Field("generisch", description="Hersteller oder 'generisch'")
    artikelnummer: Optional[str] = None
    massstab: list[str] = Field(
        ...,
        min_length=1,
        description="Maßstäbe, für die das Teil üblich ist, z. B. ['1:10']",
    )
    quelle: Quelle = Field(..., description="datenblatt | gemessen | richtwert")
    beigetragen_von: Optional[str] = None
    notiz: Optional[str] = None

    @model_validator(mode="after")
    def _massstab_pruefen(self):
        import re

        for m in self.massstab:
            if not re.match(MASSSTAB_MUSTER, m):
                raise ValueError(f"Maßstab '{m}' hat nicht das Format '1:10'")
        return self


class Reifen(Kaufteil):
    kategorie: Literal["reifen"] = "reifen"
    aussendurchmesser: float = Field(..., gt=0, description="mm, montiert und unbelastet")
    breite: float = Field(..., gt=0, description="mm, Laufflächenbreite inkl. Wulst")
    innendurchmesser: float = Field(
        ..., gt=0, description="mm, Durchmesser am Wulstsitz = Felgendurchmesser"
    )
    befestigung: Literal["kleben", "aufziehen", "beadlock"] = Field(
        ..., description="Wie der Reifen auf der Felge hält"
    )
    einlage: Optional[str] = Field(None, description="z. B. 'Schaum', 'keine'")

    @model_validator(mode="after")
    def _plausibel(self):
        if self.innendurchmesser >= self.aussendurchmesser:
            raise ValueError("innendurchmesser muss kleiner als aussendurchmesser sein")
        return self


class Mitnehmer(Kaufteil):
    """Radmitnehmer (z. B. 12-mm-Sechskant) inklusive Achsende und Radmutter."""

    kategorie: Literal["mitnehmer"] = "mitnehmer"
    form: Literal["sechskant"] = "sechskant"
    schluesselweite: float = Field(..., gt=0, description="mm, Maß über die Flächen")
    dicke: float = Field(..., gt=0, description="mm, Länge in Achsrichtung")
    achse_gewinde: str = Field(..., description="Gewinde am Achsende, z. B. 'M4'")
    achse_durchmesser: float = Field(..., gt=0, description="mm, Nenndurchmesser des Achsendes")
    radmutter_schluesselweite: float = Field(..., gt=0, description="mm")


class Druckprofil(_Basis):
    """Drucker + Düse + Material, mit den gemessenen Passungszugaben.

    Die Zugaben werden auf das Nennmaß aufgeschlagen (Durchmesser bzw.
    Schlüsselweite), nicht pro Seite.
    """

    schema_version: Literal[1] = 1
    id: str = Field(..., pattern=ID_MUSTER)
    name: str
    drucker: str
    duese: float = Field(..., gt=0, description="mm")
    material: str
    dichte: float = Field(..., gt=0, description="g/cm³, für Gewichtsschätzung")
    status: Literal["unkalibriert", "kalibriert"] = Field(
        ..., description="Erst nach dem Toleranztest auf 'kalibriert' setzen"
    )
    spiel_sechskant: float = Field(
        ..., ge=0, description="mm Zugabe auf die Schlüsselweite für Sechskant-Taschen"
    )
    spiel_bohrung: float = Field(..., ge=0, description="mm Zugabe auf Bohrungsdurchmesser")
    min_wandstaerke: float = Field(..., gt=0, description="mm")
    notiz: Optional[str] = None


KATEGORIEN: dict[str, type[Kaufteil]] = {
    "reifen": Reifen,
    "mitnehmer": Mitnehmer,
}
