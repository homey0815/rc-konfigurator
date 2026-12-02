"""Druckempfehlungen je Druckteil.

Die Werte sind Startpunkte für FDM-Drucker mit 0,4-mm-Düse. Sie richten sich nach der
Belastung des Teils: Fahrwerksteile, die bei einem Aufprall Kräfte aufnehmen, werden
voll gedruckt; Halter und Abdeckungen dürfen leichter sein.
"""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class Druckempfehlung:
    material: str
    waende: int
    fuellung: int  # Prozent
    schicht: float  # mm
    hinweis: str = ""

    def kurz(self) -> str:
        return f"{self.material} · {self.waende} Wände · {self.fuellung} % · {self.schicht:g} mm"


# (Wände, Füllung, Schichthöhe, Hinweis) je Druckteil-ID; Material kommt aus dem Profil
_TABELLE: dict[str, tuple[int, int, float, str]] = {
    "querlenker-a": (6, 100, 0.16, "Hauptlast bei Unfällen – voll drucken, flach liegend"),
    "querlenker-b": (6, 100, 0.16, "Hauptlast bei Unfällen – voll drucken, flach liegend"),
    "achsschenkel-a": (6, 100, 0.16, "voll drucken; Lagersitze nach dem Druck mit dem Lager prüfen"),
    "achsschenkel-b": (6, 100, 0.16, "voll drucken; Lagersitze nach dem Druck mit dem Lager prüfen"),
    "bulkhead-wange": (5, 60, 0.2, "liegt auf der Außenseite, Lagersitz senkrecht"),
    "bulkhead-bruecke": (4, 50, 0.2, ""),
    "daempferbruecke": (5, 100, 0.2, "stehend drucken (Schräge 45°, ohne Stützen); dünn und hoch belastet – voll drucken"),
    "lenkfuehrung": (4, 40, 0.16, "Tunnel nach dem Druck mit dem Schieber auf Leichtgängigkeit prüfen"),
    "lenkschieber": (4, 100, 0.12, "feine Schichten für eine glatte Gleitfläche"),
    "mittelwellenbock": (5, 60, 0.2, ""),
    "getriebetraeger": (5, 60, 0.2, "Langlöcher für das Zahnflankenspiel nicht nacharbeiten müssen: Maßhaltigkeit prüfen"),
    "riemenscheibe": (4, 100, 0.12, "feine Schichten für saubere Zähne"),
    "spannrollenhalter": (5, 60, 0.2, "Langloch senkrecht – liegend drucken, damit es maßhaltig bleibt"),
    "servopfosten": (3, 40, 0.2, ""),
    "akkuhalter": (3, 30, 0.2, ""),
    "karosseriepfosten": (3, 40, 0.2, ""),
    "felge": (4, 40, 0.16, "Sichtseite liegt auf dem Bett – glatte Druckplatte für schöne Optik"),
    "chassisplatte": (4, 40, 0.2, "Gyroid-Füllung; Warping vermeiden (Brim, Druckraum geschlossen)"),
    "chassisplatte-vorn": (4, 40, 0.2, "Oberseite liegt auf dem Bett; Gyroid-Füllung"),
    "chassisplatte-hinten": (4, 40, 0.2, "Oberseite liegt auf dem Bett; Gyroid-Füllung"),
    "plattenverbinder": (4, 100, 0.2, ""),
}


def empfehlung(teil_id: str, material: str) -> Druckempfehlung:
    if teil_id == "reifen-tpu":
        return Druckempfehlung("TPU 95A", 2, 15, 0.2,
                               "weiches Material: langsam drucken (ca. 30 mm/s), Gyroid-Füllung für die Dämpfung")
    w, f, sch, h = _TABELLE.get(teil_id, (4, 40, 0.2, ""))
    hinweis = h
    if material.upper().startswith("PLA") and teil_id in ("querlenker-a", "querlenker-b", "achsschenkel-a", "achsschenkel-b",
                                                           "daempferbruecke", "bulkhead-wange"):
        hinweis = (hinweis + "; " if hinweis else "") + "PLA wird bei Wärme weich und bricht spröde – PETG oder ASA besser"
    return Druckempfehlung(material, w, f, sch, hinweis)
