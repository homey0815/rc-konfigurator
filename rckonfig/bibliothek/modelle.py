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
from typing import ClassVar, Literal, Optional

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
    gewicht: Optional[float] = Field(None, gt=0, description="g")
    link: Optional[str] = Field(None, pattern=r"^https?://", description="Hersteller- oder Händlerseite")
    geschaetzt: list[str] = Field(
        default_factory=list,
        description="Felder, die nicht aus dem Datenblatt stammen (z. B. ['laschen_hoehe'])",
    )
    notiz: Optional[str] = None

    @model_validator(mode="after")
    def _geschaetzt_pruefen(self):
        unbekannt = [f for f in self.geschaetzt if f not in type(self).model_fields]
        if unbekannt:
            raise ValueError(f"geschaetzt nennt unbekannte Felder: {', '.join(unbekannt)}")
        return self

    # Felder, die auf andere Kaufteile verweisen: {feldname: kategorie}
    REFERENZEN: ClassVar[dict[str, str]] = {}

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
    bauraum: list[float] = Field(
        [256, 256, 256], min_length=3, max_length=3, description="mm, X Y Z des Druckbetts"
    )
    fuellgrad: float = Field(0.5, gt=0, le=1, description="Anteil Vollmaterial für Gewichtsschätzung")
    notiz: Optional[str] = None


class Felge(Kaufteil):
    kategorie: Literal["felge"] = "felge"
    sitz_durchmesser: float = Field(..., gt=0, description="mm, Wulstsitz = Reifen-Innendurchmesser")
    breite: float = Field(..., gt=0, description="mm")
    einpresstiefe: float = Field(..., description="mm, positiv = Anlagefläche nach außen")
    mitnehmer_form: Literal["sechskant"] = "sechskant"
    mitnehmer_sw: float = Field(..., gt=0, description="mm, Schlüsselweite der Aufnahme")


class Lager(Kaufteil):
    kategorie: Literal["lager"] = "lager"
    innen: float = Field(..., gt=0, description="mm")
    aussen: float = Field(..., gt=0, description="mm")
    breite: float = Field(..., gt=0, description="mm")

    @model_validator(mode="after")
    def _plausibel(self):
        if self.innen >= self.aussen:
            raise ValueError("innen muss kleiner als aussen sein")
        return self


class Motor(Kaufteil):
    kategorie: Literal["motor"] = "motor"
    typ: Literal["brushed", "brushless"]
    durchmesser: float = Field(..., gt=0, description="mm, Gehäuse")
    laenge: float = Field(..., gt=0, description="mm, Gehäuse ohne Welle")
    welle_d: float = Field(..., gt=0, description="mm")
    welle_laenge: float = Field(..., gt=0, description="mm, ab Stirnfläche")
    lochabstand: float = Field(..., gt=0, description="mm, Abstand der zwei Befestigungslöcher")
    loch_gewinde: str = Field("M3", description="z. B. M3")
    kv: float = Field(..., gt=0, description="U/min pro Volt (bei Brushed: Leerlauf / Nennspannung)")


class Ritzel(Kaufteil):
    kategorie: Literal["ritzel"] = "ritzel"
    modul: float = Field(..., gt=0, description="mm (64DP = 0,397; 48DP = 0,529)")
    zaehne: int = Field(..., ge=8)
    bohrung: float = Field(..., gt=0, description="mm, muss zur Motorwelle passen")
    breite: float = Field(..., gt=0)


class Hauptzahnrad(Kaufteil):
    kategorie: Literal["hauptzahnrad"] = "hauptzahnrad"
    modul: float = Field(..., gt=0)
    zaehne: int = Field(..., ge=20)
    breite: float = Field(..., gt=0)


class Regler(Kaufteil):
    kategorie: Literal["regler"] = "regler"
    laenge: float = Field(..., gt=0)
    breite: float = Field(..., gt=0)
    hoehe: float = Field(..., gt=0)
    zellen_max: int = Field(..., ge=1, description="maximale LiPo-Zellenzahl")


class Servo(Kaufteil):
    kategorie: Literal["servo"] = "servo"
    laenge: float = Field(..., gt=0, description="mm, Gehäuse ohne Laschen")
    breite: float = Field(..., gt=0)
    hoehe: float = Field(..., gt=0, description="mm, Gehäuse ohne Abtrieb")
    laschen_lochabstand: float = Field(..., gt=0, description="mm, Mitte zu Mitte")
    laschen_hoehe: float = Field(..., gt=0, description="mm, Unterseite Gehäuse bis Unterseite Lasche")
    abtrieb_versatz: float = Field(..., gt=0, description="mm, Gehäuse-Stirnseite bis Abtriebsachse")


class Akku(Kaufteil):
    kategorie: Literal["akku"] = "akku"
    laenge: float = Field(..., gt=0)
    breite: float = Field(..., gt=0)
    hoehe: float = Field(..., gt=0)
    zellen: int = Field(..., ge=1, description="LiPo-Zellen in Reihe")
    kapazitaet: float = Field(..., gt=0, description="mAh")


class Empfaenger(Kaufteil):
    kategorie: Literal["empfaenger"] = "empfaenger"
    laenge: float = Field(..., gt=0)
    breite: float = Field(..., gt=0)
    hoehe: float = Field(..., gt=0)


class Daempfer(Kaufteil):
    kategorie: Literal["daempfer"] = "daempfer"
    laenge: float = Field(..., gt=0, description="mm, Auge zu Auge, ausgefedert")
    hub: float = Field(..., gt=0, description="mm")
    koerper_d: float = Field(..., gt=0, description="mm, inkl. Feder")
    auge_bohrung: float = Field(..., gt=0, description="mm")


class Differential(Kaufteil):
    kategorie: Literal["differential"] = "differential"
    breite: float = Field(..., gt=0, description="mm, Abtrieb zu Abtrieb (Außenflächen)")
    koerper_d: float = Field(..., gt=0, description="mm, größter Durchmesser inkl. Riemenscheibe")
    lager: str = Field(..., description="id aus bibliothek/lager, je Seite eins")
    riemenscheibe_zaehne: int = Field(..., ge=10)
    riemenscheibe_versatz: float = Field(
        ..., description="mm, Mitte Riemenscheibe zu Mitte Differential (+ = links)"
    )
    riemen_teilung: float = Field(..., gt=0, description="mm, z. B. 3 für S3M/HTD3")
    riemen_breite_max: float = Field(..., gt=0, description="mm")

    REFERENZEN: ClassVar[dict[str, str]] = {"lager": "lager"}


class Riemenscheibe(Kaufteil):
    kategorie: Literal["riemenscheibe"] = "riemenscheibe"
    teilung: float = Field(..., gt=0)
    zaehne: int = Field(..., ge=10)
    breite: float = Field(..., gt=0)
    bohrung: float = Field(..., gt=0)


class Riemen(Kaufteil):
    """Eine Riemenreihe: gleiches Profil und gleiche Breite, verschiedene Längen."""

    kategorie: Literal["riemen"] = "riemen"
    profil: str = Field(..., description="z. B. S3M, HTD3, 2GT")
    teilung: float = Field(..., gt=0)
    breite: float = Field(..., gt=0)
    zaehne: list[int] = Field(..., min_length=1, description="lieferbare Zähnezahlen")


class Antriebswelle(Kaufteil):
    kategorie: Literal["antriebswelle"] = "antriebswelle"
    art: Literal["knochen", "cvd"]
    laenge: float = Field(..., gt=0, description="mm, Einbaulänge Diff-Abtrieb bis Achsschenkel-Innenseite")
    ausgleich: float = Field(1.5, ge=0, description="mm, erlaubte Abweichung (Längenausgleich)")


KATEGORIEN: dict[str, type[Kaufteil]] = {
    "reifen": Reifen,
    "felge": Felge,
    "mitnehmer": Mitnehmer,
    "lager": Lager,
    "motor": Motor,
    "ritzel": Ritzel,
    "hauptzahnrad": Hauptzahnrad,
    "regler": Regler,
    "servo": Servo,
    "akku": Akku,
    "empfaenger": Empfaenger,
    "daempfer": Daempfer,
    "differential": Differential,
    "riemenscheibe": Riemenscheibe,
    "riemen": Riemen,
    "antriebswelle": Antriebswelle,
}

KATEGORIE_NAMEN: dict[str, str] = {
    "reifen": "Reifen",
    "felge": "Felge",
    "mitnehmer": "Radmitnehmer",
    "lager": "Kugellager",
    "motor": "Motor",
    "ritzel": "Ritzel",
    "hauptzahnrad": "Hauptzahnrad",
    "regler": "Fahrtregler",
    "servo": "Lenkservo",
    "akku": "Akku",
    "empfaenger": "Empfänger",
    "daempfer": "Stoßdämpfer",
    "differential": "Differential",
    "riemenscheibe": "Riemenscheibe",
    "riemen": "Zahnriemen",
    "antriebswelle": "Antriebswelle",
}


# ---------------------------------------------------------------------------
# Rollen: wofür ein Kaufteil im Fahrzeug verwendet wird. Eine Kategorie kann
# mehrere Rollen haben (Kugellager als Radlager und als Mittelwellenlager).
ROLLEN: dict[str, str] = {
    "reifen": "reifen",
    "felge": "felge",
    "mitnehmer": "mitnehmer",
    "radlager": "lager",
    "differential": "differential",
    "daempfer": "daempfer",
    "motor": "motor",
    "ritzel": "ritzel",
    "hauptzahnrad": "hauptzahnrad",
    "regler": "regler",
    "servo": "servo",
    "akku": "akku",
    "empfaenger": "empfaenger",
    "mittelwellenlager": "lager",
    "riemenscheibe": "riemenscheibe",
    "riemen": "riemen",
}

ROLLEN_NAMEN: dict[str, str] = {
    "reifen": "Reifen",
    "felge": "Felgen",
    "mitnehmer": "Radmitnehmer",
    "radlager": "Radlager",
    "differential": "Differential",
    "daempfer": "Stoßdämpfer",
    "motor": "Motor",
    "ritzel": "Ritzel",
    "hauptzahnrad": "Hauptzahnrad",
    "regler": "Fahrtregler",
    "servo": "Lenkservo",
    "akku": "Akku",
    "empfaenger": "Empfänger",
    "mittelwellenlager": "Lager Mittelwelle",
    "riemenscheibe": "Riemenscheibe Mittelwelle",
    "riemen": "Zahnriemen (Reihe)",
}


class MassstabVorgabe(_Basis):
    """Grundmaße und Kaufteil-Vorauswahl für einen Maßstab.

    Alle Werte sind Startwerte – in der Oberfläche überschreibbar.
    """

    schema_version: Literal[1] = 1
    massstab: str = Field(..., pattern=MASSSTAB_MUSTER)
    name: str
    radstand: float = Field(..., gt=0)
    spur: float = Field(..., gt=0, description="mm, Radmitte zu Radmitte")
    bodenfreiheit: float = Field(..., gt=0, description="mm, Unterkante Chassisplatte")
    plattendicke: float = Field(..., gt=0)
    plattenbreite: float = Field(..., gt=0)
    ueberhang_vorn: float = Field(..., ge=0, description="mm, Platte vor der Vorderachse")
    ueberhang_hinten: float = Field(..., ge=0)
    bulkhead_tiefe: float = Field(..., gt=0, description="mm, in Fahrtrichtung")
    stift_d: float = Field(..., gt=0, description="mm, Querlenker- und Achsschenkelstifte")
    schraube: str = Field(..., description="Standardschraube, z. B. M3")
    schraube_d: float = Field(..., gt=0)
    wand: float = Field(..., gt=0, description="mm, Grundwandstärke der Druckteile")
    rad_aussendurchmesser: float = Field(..., gt=0, description="für gedruckte Reifen")
    radbreite: float = Field(..., gt=0, description="für gedruckte Felgen/Reifen")
    felgensitz_d: float = Field(..., gt=0, description="für gedruckte Felge + gedruckten Reifen")
    mittelwelle_zaehne: int = Field(..., ge=10, description="gedruckte Riemenscheibe Mittelwelle")
    mittelwelle_x_anteil: float = Field(
        ..., description="Lage der Mittelwelle als Anteil des Radstands (−0,1 = leicht hinter der Mitte)"
    )
    karosserie_hoehe: float = Field(..., gt=0, description="mm, Oberkante Karosseriehalter über Boden")
    kaufteile: dict[str, str] = Field(default_factory=dict, description="Vorauswahl je Rolle")
    notiz: Optional[str] = None

    @property
    def faktor(self) -> float:
        """Größenfaktor relativ zu 1:10 für kleine Konstruktionsmaße."""
        return self.radstand / 257.0

    @property
    def schluessel(self) -> str:
        return self.massstab.replace(":", "-")
