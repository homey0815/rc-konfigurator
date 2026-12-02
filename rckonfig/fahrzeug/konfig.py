"""Fahrzeug-Konfiguration und ihre Auflösung gegen Bibliothek und Maßstab-Vorgabe.

Die Konfiguration speichert nur, was der Nutzer *abweichend* gewählt hat. Alles
andere kommt aus der Maßstab-Vorgabe. So bleibt eine gespeicherte Projektdatei
kurz, und Verbesserungen an den Vorgaben wirken auch auf alte Projekte.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Literal, Optional

from pydantic import BaseModel, ConfigDict, Field

from ..bibliothek import Bibliothek
from ..bibliothek.modelle import ROLLEN, ROLLEN_NAMEN, Druckprofil, Kaufteil, MassstabVorgabe
from ..generatoren.felgen_designs import FelgenDesign, Speichen
from .baugruppen import ANTRIEB, BAUGRUPPE, BAUGRUPPEN


class KonfigFehler(Exception):
    """Konfiguration kann so nicht gebaut werden. Enthält alle gefundenen Gründe."""

    def __init__(self, gruende: list[str]):
        super().__init__("; ".join(gruende))
        self.gruende = gruende


class FelgenOptionen(BaseModel):
    model_config = ConfigDict(extra="forbid")
    einpresstiefe: float = Field(3.0, description="mm, nur für gedruckte Felgen")
    design: FelgenDesign = Field(default_factory=Speichen)


class ReifenOptionen(BaseModel):
    model_config = ConfigDict(extra="forbid")
    aussendurchmesser: Optional[float] = Field(None, gt=0, description="mm, leer = Vorgabe")
    profil: Literal["rillen", "slick"] = "rillen"
    rillen: int = Field(3, ge=0, le=8)


class LenkungsOptionen(BaseModel):
    model_config = ConfigDict(extra="forbid")
    einschlag: float = Field(30.0, ge=10, le=45, description="° Soll-Einschlag des kurveninneren Rads")
    ackermann: float = Field(100.0, ge=0, le=150, description="% Ackermann-Anteil bei 20° Einschlag")
    servo_weg: float = Field(35.0, ge=15, le=60, description="° Servoausschlag je Seite")


class FahrwerkOptionen(BaseModel):
    model_config = ConfigDict(extra="forbid")
    sturz_aenderung: float = Field(
        -1.0, ge=-4, le=1, description="° Sturzänderung bei 5 mm Einfedern (1:10, skaliert), negativ = Rad oben nach innen"
    )


class FahrzeugKonfig(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: str = Field("mein-rc-auto", pattern=r"^[A-Za-z0-9_\-]+$")
    massstab: str = "1:10"
    antrieb: str = "heck_riemen"
    druckprofil: str = "x2d-petg-04"
    radstand: Optional[float] = Field(None, gt=0)
    spur: Optional[float] = Field(None, gt=0)
    bodenfreiheit: Optional[float] = Field(None, gt=0)
    bezug: dict[str, str] = Field(default_factory=dict)
    kaufteile: dict[str, str] = Field(default_factory=dict)
    felge: FelgenOptionen = Field(default_factory=FelgenOptionen)
    reifen: ReifenOptionen = Field(default_factory=ReifenOptionen)
    lenkung: LenkungsOptionen = Field(default_factory=LenkungsOptionen)
    fahrwerk: FahrwerkOptionen = Field(default_factory=FahrwerkOptionen)


def benoetigte_rollen(antrieb: str, bezug: dict[str, str]) -> list[str]:
    rollen = [
        "mitnehmer", "radlager", "differential", "daempfer", "motor", "ritzel",
        "hauptzahnrad", "regler", "servo", "akku", "empfaenger", "mittelwellenlager", "riemen",
    ]
    if bezug.get("reifen") == "kaufen":
        rollen.insert(0, "reifen")
    if bezug.get("felgen") == "kaufen":
        rollen.insert(1, "felge")
    if bezug.get("riemenscheibe") == "kaufen":
        rollen.append("riemenscheibe")
    return rollen


@dataclass
class Aufgeloest:
    konfig: FahrzeugKonfig
    vorgabe: MassstabVorgabe
    profil: Druckprofil
    radstand: float
    spur: float
    bodenfreiheit: float
    bezug: dict[str, str]
    teile: dict[str, Kaufteil]
    diff_lager: Kaufteil
    hinweise: list[str] = field(default_factory=list)

    @property
    def vorn_angetrieben(self) -> bool:
        return ANTRIEB[self.konfig.antrieb].vorn_angetrieben

    def t(self, rolle: str):
        return self.teile[rolle]


def aufloesen(konfig: FahrzeugKonfig, bib: Bibliothek) -> Aufgeloest:
    fehler: list[str] = []
    hinweise: list[str] = []

    try:
        vorgabe = bib.vorgabe(konfig.massstab)
    except KeyError as e:
        raise KonfigFehler([str(e.args[0])]) from None
    try:
        profil = bib.profil(konfig.druckprofil)
    except KeyError as e:
        raise KonfigFehler([str(e.args[0])]) from None

    antrieb = ANTRIEB.get(konfig.antrieb)
    if antrieb is None:
        fehler.append(f"Unbekannte Antriebsart '{konfig.antrieb}'")
    elif not antrieb.verfuegbar:
        fehler.append(f"Antriebsart '{antrieb.name}' ist noch in Planung")

    bezug: dict[str, str] = {}
    for bg in BAUGRUPPEN:
        wahl = konfig.bezug.get(bg.id, bg.standard)
        if wahl not in bg.optionen:
            if wahl in bg.geplant:
                fehler.append(f"{bg.name}: '{wahl}' ist noch in Planung")
            else:
                fehler.append(f"{bg.name}: '{wahl}' ist nicht möglich ({', '.join(bg.optionen)})")
            wahl = bg.standard
        bezug[bg.id] = wahl
    for unbekannt in set(konfig.bezug) - set(BAUGRUPPE):
        hinweise.append(f"Unbekannte Baugruppe '{unbekannt}' ignoriert")

    teile: dict[str, Kaufteil] = {}
    for rolle in benoetigte_rollen(konfig.antrieb, bezug):
        kat = ROLLEN[rolle]
        teil_id = konfig.kaufteile.get(rolle) or vorgabe.kaufteile.get(rolle)
        teil = bib.teile.get(kat, {}).get(teil_id) if teil_id else None
        if teil is None:
            passende = bib.fuer_massstab(kat, konfig.massstab)
            if passende:
                teil = passende[0]
                if teil_id:
                    hinweise.append(f"{ROLLEN_NAMEN[rolle]}: '{teil_id}' nicht gefunden, nehme '{teil.id}'")
            else:
                fehler.append(
                    f"{ROLLEN_NAMEN[rolle]}: kein Kaufteil für {konfig.massstab} in der Bibliothek"
                )
                continue
        if konfig.massstab not in teil.massstab:
            hinweise.append(
                f"{ROLLEN_NAMEN[rolle]} '{teil.name}' ist nicht für {konfig.massstab} gelistet"
            )
        teile[rolle] = teil

    if fehler:
        raise KonfigFehler(fehler)

    diff_lager = bib.teile["lager"][teile["differential"].lager]  # Referenz ist geprüft
    a = Aufgeloest(
        konfig=konfig,
        vorgabe=vorgabe,
        profil=profil,
        radstand=konfig.radstand or vorgabe.radstand,
        spur=konfig.spur or vorgabe.spur,
        bodenfreiheit=konfig.bodenfreiheit or vorgabe.bodenfreiheit,
        bezug=bezug,
        teile=teile,
        diff_lager=diff_lager,
        hinweise=hinweise,
    )
    _vertraeglichkeit(a)
    return a


def _vertraeglichkeit(a: Aufgeloest) -> None:
    """Prüft, ob die gewählten Kaufteile zueinander passen."""
    f: list[str] = []
    t = a.teile
    if abs(t["ritzel"].modul - t["hauptzahnrad"].modul) > 0.005:
        f.append(
            f"Ritzel (Modul {t['ritzel'].modul}) und Hauptzahnrad (Modul {t['hauptzahnrad'].modul}) passen nicht zusammen"
        )
    if abs(t["ritzel"].bohrung - t["motor"].welle_d) > 0.05:
        f.append(
            f"Ritzelbohrung {t['ritzel'].bohrung} mm passt nicht zur Motorwelle {t['motor'].welle_d} mm"
        )
    if abs(t["riemen"].teilung - t["differential"].riemen_teilung) > 0.01:
        f.append(
            f"Riemen ({t['riemen'].profil}, {t['riemen'].teilung} mm) passt nicht zur Riemenscheibe des Differentials ({t['differential'].riemen_teilung} mm)"
        )
    if t["riemen"].breite > t["differential"].riemen_breite_max + 0.01:
        f.append(
            f"Riemen {t['riemen'].breite} mm ist breiter als die Diff-Riemenscheibe ({t['differential'].riemen_breite_max} mm)"
        )
    if "riemenscheibe" in t:
        rs = t["riemenscheibe"]
        if abs(rs.teilung - t["riemen"].teilung) > 0.01:
            f.append("Riemenscheibe Mittelwelle hat eine andere Teilung als der Riemen")
        if abs(rs.bohrung - t["mittelwellenlager"].innen) > 0.05:
            f.append(
                f"Riemenscheibe (Bohrung {rs.bohrung} mm) passt nicht auf die Mittelwelle "
                f"(Ø{t['mittelwellenlager'].innen} mm aus dem Mittelwellenlager)"
            )
    if "felge" in t and abs(t["felge"].mitnehmer_sw - t["mitnehmer"].schluesselweite) > 0.05:
        f.append(
            f"Felge nimmt {t['felge'].mitnehmer_sw}-mm-Mitnehmer auf, gewählt ist {t['mitnehmer'].schluesselweite} mm"
        )
    if "felge" in t and "reifen" in t:
        if abs(t["felge"].sitz_durchmesser - t["reifen"].innendurchmesser) > 0.6:
            f.append(
                f"Reifen (innen Ø{t['reifen'].innendurchmesser}) passt nicht auf die Felge (Ø{t['felge'].sitz_durchmesser})"
            )
    if t["regler"].zellen_max < t["akku"].zellen:
        f.append(
            f"Fahrtregler verträgt höchstens {t['regler'].zellen_max}S, Akku hat {t['akku'].zellen}S"
        )
    if f:
        raise KonfigFehler(f)
