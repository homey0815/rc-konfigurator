"""Baugruppen und Antriebsarten.

Eine Baugruppe hat erlaubte Bezugsarten:
- "kaufen":  Kaufteil aus der Bibliothek
- "drucken": wird vom Konfigurator erzeugt
- "ohne":    wird weggelassen (nur bei optionalen Baugruppen)
Bezugsarten in `geplant` werden in der Oberfläche angezeigt, sind aber noch nicht wählbar.
"""

from __future__ import annotations

from dataclasses import dataclass, field


@dataclass(frozen=True)
class Baugruppe:
    id: str
    name: str
    gruppe: str
    optionen: tuple[str, ...]
    standard: str
    geplant: tuple[str, ...] = ()
    beschreibung: str = ""

    @property
    def waehlbar(self) -> bool:
        return len(self.optionen) > 1


BAUGRUPPEN: tuple[Baugruppe, ...] = (
    Baugruppe("reifen", "Reifen", "Räder", ("kaufen", "drucken"), "kaufen",
              beschreibung="Drucken = TPU-Reifen passend zur Felge"),
    Baugruppe("felgen", "Felgen", "Räder", ("kaufen", "drucken"), "drucken",
              beschreibung="Drucken = Felgen-Generator mit Design und Einpresstiefe"),
    Baugruppe("riemenscheibe", "Riemenscheibe Mittelwelle", "Antrieb", ("kaufen", "drucken"), "drucken"),
    Baugruppe("differential", "Differentiale", "Antrieb", ("kaufen",), "kaufen", geplant=("drucken",)),
    Baugruppe("daempfer", "Stoßdämpfer", "Fahrwerk", ("kaufen",), "kaufen", geplant=("drucken",)),
    Baugruppe("karosseriehalter", "Karosseriehalter", "Chassis", ("drucken", "ohne"), "drucken"),
    # immer gedruckt
    Baugruppe("chassis", "Chassisplatte", "Chassis", ("drucken",), "drucken"),
    Baugruppe("bulkheads", "Bulkheads", "Fahrwerk", ("drucken",), "drucken"),
    Baugruppe("querlenker", "Querlenker", "Fahrwerk", ("drucken",), "drucken"),
    Baugruppe("achsschenkel", "Achsschenkel", "Fahrwerk", ("drucken",), "drucken"),
    Baugruppe("daempferbruecken", "Dämpferbrücken", "Fahrwerk", ("drucken",), "drucken"),
    Baugruppe("lenkung", "Lenkführung und Lenkschieber", "Fahrwerk", ("drucken",), "drucken"),
    Baugruppe("getriebe", "Getriebeträger und Mittelwellenbock", "Antrieb", ("drucken",), "drucken"),
    Baugruppe("halter", "Servo- und Akkuhalter", "Chassis", ("drucken",), "drucken"),
)

BAUGRUPPE: dict[str, Baugruppe] = {b.id: b for b in BAUGRUPPEN}


@dataclass(frozen=True)
class Antrieb:
    id: str
    name: str
    verfuegbar: bool
    vorn_angetrieben: bool
    beschreibung: str = ""


ANTRIEBE: tuple[Antrieb, ...] = (
    Antrieb("heck_riemen", "Heckantrieb, Riemen", True, False,
            "Mittelwelle mit Hauptzahnrad, ein Riemen zum Hinterachs-Differential"),
    Antrieb("allrad_riemen", "Allrad, zwei Riemen", True, True,
            "Klassischer Tourenwagen: Mittelwelle, Riemen nach vorn und hinten"),
    Antrieb("allrad_kardan", "Allrad, Kardanwelle", False, True,
            "In Planung: Kardanwelle mit Kegelrad-Differentialen"),
)

ANTRIEB: dict[str, Antrieb] = {a.id: a for a in ANTRIEBE}

BEZUG_NAMEN = {"kaufen": "Kaufen", "drucken": "Drucken", "ohne": "Ohne"}
