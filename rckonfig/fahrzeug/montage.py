"""Montageanleitung aus dem berechneten Fahrzeug.

Jeder Schritt nennt die Teile, die dabei dazukommen (als Vorschau-IDs bzw. deren
Anfang). Die Oberfläche blendet damit Schritt für Schritt ein; der Export schreibt
dieselben Schritte als Markdown.

Zuordnung eines Vorschaukörpers zu einem Eintrag: id == eintrag oder
id beginnt mit eintrag + "-".
"""

from __future__ import annotations

from dataclasses import dataclass, field


@dataclass
class Schritt:
    titel: str
    text: list[str]
    teile: list[str] = field(default_factory=list)


def passt(vorschau_id: str, eintrag: str) -> bool:
    return vorschau_id == eintrag or vorschau_id.startswith(eintrag + "-")


def anleitung(e) -> list[Schritt]:
    a, L = e.aufgeloest, e.layout
    t = a.teile
    s = L.s
    ids = {d.id for d in e.druckteile}
    sch = a.vorgabe.schraube
    allrad = a.vorn_angetrieben
    schritte: list[Schritt] = []

    # ------------------------------------------------------------ Vorbereitung
    text = [
        "Alle Druckteile entgraten und Bohrungen mit einem passenden Bohrer leicht nachziehen.",
        f"Radlager ({L.rl.innen:g}×{L.rl.aussen:g}×{L.rl.breite:g}) von beiden Seiten in die Achsschenkel drücken – "
        "am besten mit einem Schraubstock und zwei Unterlegscheiben, nicht schlagen.",
        f"Diff-Lager ({L.diff_lager.innen:g}×{L.diff_lager.aussen:g}×{L.diff_lager.breite:g}) von außen in die "
        "Bulkhead-Wangen drücken.",
        f"Je ein Mittelwellenlager in Mittelwellenbock und Getriebeträger drücken.",
        "Sitzt ein Lager zu stramm oder zu lose, im Druckprofil `spiel_bohrung` anpassen und das Teil neu drucken.",
    ]
    schritte.append(Schritt("Lager einpressen", text, []))

    # ------------------------------------------------------------ Platte
    if "plattenverbinder" in ids:
        schritte.append(Schritt(
            "Chassisplatte zusammensetzen",
            ["Den Plattenverbinder in die Tasche auf der Unterseite legen und beide Hälften mit "
             f"vier Schrauben {sch} und Muttern verbinden.",
             "Auf einer ebenen Fläche anziehen, damit die Platte nicht verzogen wird."],
            ["chassisplatte-vorn", "chassisplatte-hinten", "plattenverbinder"]))
    else:
        schritte.append(Schritt("Chassisplatte", ["Platte auf einer ebenen Fläche bereitlegen. Alle Schrauben "
                                                  "kommen von unten durch die Platte."], ["chassisplatte"]))

    # ------------------------------------------------------------ Bulkheads + Diff
    diffs = ["diff-hinten"] + (["diff-vorn"] if allrad else [])
    schritte.append(Schritt(
        "Bulkheads und Differential" + ("e" if allrad else ""),
        ["Je zwei Bulkhead-Wangen pro Achse von unten mit der Platte verschrauben, zunächst nur leicht.",
         "Differential mit seinen Abtrieben in die Lager der Wangen setzen; die Riemenscheibe zeigt zur linken Seite."
         + (" Vorn genauso." if allrad else " Vorn bleibt der Raum zwischen den Wangen frei."),
         "Bulkhead-Brücke oben aufsetzen und alle Schrauben über Kreuz anziehen. Das Diff muss sich leicht drehen."],
        ["bulkhead-wange", "bulkhead-bruecke"] + diffs))

    # ------------------------------------------------------------ Antrieb
    riemen = ["riemen-hinten"] + (["riemen-vorn"] if allrad else [])
    rs = "riemenscheibe"
    texte = [
        "Mittelwellenbock und Getriebeträger von unten an die Platte schrauben.",
        "Mittelwelle durch Bock und Getriebeträger schieben: zuerst die Riemenscheibe "
        + ("(zweispurig: die vordere Spur liegt außen)" if allrad else "")
        + ", dann das Hauptzahnrad zwischen Bock und Träger. Madenschraube auf die Abflachung.",
        f"Riemen hinten ({e.kennwerte['Riemen hinten']}) über Mittelwelle und Diff legen.",
    ]
    if allrad:
        texte.append(f"Riemen vorn ({e.kennwerte['Riemen vorn']}) auflegen. Spannrollenhalter neben dem "
                     "Riemen auf die Platte schrauben, die zwei Lager als Rolle auf die Achsschraube stecken "
                     f"und im Langloch nach unten drücken, bis der Riemen straff ist (ca. "
                     f"{L.sp_h:.0f} mm unter der geraden Linie). Er darf sich nicht mehr überspringen lassen, "
                     "aber das Diff muss leicht drehen.")
    texte += [
        f"Ritzel ({t['ritzel'].zaehne} Z) auf die Motorwelle, Madenschraube auf die Abflachung.",
        "Motor von außen an den Getriebeträger schrauben. Vor dem Festziehen einen Papierstreifen zwischen "
        "Ritzel und Hauptzahnrad legen, Motor andrücken, Schrauben anziehen, Papier herausdrehen – "
        "so stimmt das Zahnflankenspiel.",
    ]
    schritte.append(Schritt("Mittelwelle, Riemen und Motor", texte,
                            ["mittelwellenbock", "getriebetraeger", "spannrollenhalter", "spannrolle", rs, "mittelwelle", "hauptzahnrad", "motor",
                             "ritzel"] + riemen))

    # ------------------------------------------------------------ Fahrwerk
    wellen = ["welle-hinten"] + (["welle-vorn"] if allrad else [])
    schritte.append(Schritt(
        "Querlenker und Achsschenkel",
        [f"Querlenker mit Stiften Ø{L.stift:g} durch die Laschen der Wangen befestigen. Sie müssen frei "
         "auf und ab schwingen. Querlenker A kommt vorn links und hinten rechts, B vorn rechts und hinten "
         "links – der Ausleger für den Dämpfer zeigt immer vom Fahrzeug weg nach vorn bzw. hinten.",
         "Achsschenkel A gehört vorn links und hinten rechts, B vorn rechts und hinten links "
         "(Lenkhebel zeigt immer zur Fahrzeugmitte).",
         f"Achsschenkel mit einem Stift Ø{L.stift:g} von oben durch Gabel und Querlenkerauge befestigen.",
         "Antriebswellen zwischen Diff-Abtrieb und Radachse einsetzen."
         + ("" if allrad else " Vorn kommt statt der Antriebswelle eine einfache Radachse in die Lager.")],
        ["querlenker", "achsschenkel-a", "achsschenkel-b"] + wellen))

    loch = {0: "unteren", 1: "mittleren", 2: "oberen"}.get(L.sturz_loecher.index(L.z_sturz)
                                                         if L.z_sturz in L.sturz_loecher else 1, "mittleren")
    schritte.append(Schritt(
        "Dämpferbrücken, Dämpfer und Sturzstangen",
        ["Dämpferbrücken außen an die Bulkhead-Wangen schrauben – der gekröpfte Ausleger zeigt nach außen.",
         f"Dämpfer unten vorn am Ausleger des Querlenkers, oben an der Rückseite des Brücken-Auslegers "
         "befestigen (je eine Distanzhülse zwischen Auge und Lasche).",
         f"Sturzstangen vom Kugelkopf oben auf dem Achsschenkel zum {loch} Loch der Dämpferbrücke"
         + (" (Kugelkopf auf der Innenseite der Brücke, damit die Stange am Dämpfer vorbeiläuft)."
            if L.sturz_hinten else "."),
         f"Länge so einstellen, dass das Rad senkrecht steht ({e.kennwerte['Sturz einstellen']}). "
         "Für mehr Grip später ca. −1° Sturz."],
        ["daempferbruecke", "daempfer", "sturz"]))

    # ------------------------------------------------------------ Lenkung
    schritte.append(Schritt(
        "Lenkung",
        ["Je eine Lenkführung vorn und hinten von unten mit der Platte verschrauben.",
         "Lenkschieber in die Führungen schieben. Hinten den Schieber mittig ausrichten und mit dem Stift "
         "durch das mittlere Loch fixieren; vorn bleibt das Loch frei.",
         "Kugelköpfe in die Lenkhebel und in die Schieber schrauben, Spurstangen einhängen "
         f"(Länge Mitte–Mitte siehe Einkaufsliste).",
         "Servo auf die Servopfosten schrauben. Vorher am Sender auf Mitte stellen!",
         f"Servo-Saver aufsetzen, Kugelkopf in {L.servohebel:.0f} mm Abstand zur Servoachse, Hebel zeigt nach vorn.",
         "Die Servostange teilt sich mit der rechten Spurstange den Kugelkopf am vorderen Schieber "
         "(zwei Kugelpfannen übereinander, längere Kugelkopfschraube)."],
        ["lenkfuehrung", "lenkschieber", "spur", "servopfosten", "servo", "servosaver", "servostange"]))

    # ------------------------------------------------------------ Elektronik
    schritte.append(Schritt(
        "Akku und Elektronik",
        ["Akkuhalter vor und hinter dem Akku festschrauben, Klettband durch die Schlitze ziehen.",
         "Fahrtregler und Empfänger mit doppelseitigem Klebeband an den gezeigten Stellen befestigen, "
         "Kabel mit Kabelbindern sichern – nichts darf an Riemen oder Zahnrädern streifen."],
        ["akkuhalter", "akku", "regler", "empfaenger"]))

    # ------------------------------------------------------------ Räder
    rad_text = []
    if a.bezug["reifen"] == "drucken":
        rad_text.append("TPU-Reifen über die Felge ziehen (in warmem Wasser geht es leichter) und an den "
                        "Hörnern mit Sekundenkleber fixieren.")
    else:
        rf = t["reifen"]
        rad_text.append("Reifen mit Einlage auf die Felge setzen und " +
                        ("rundum mit Sekundenkleber für Reifen verkleben." if rf.befestigung == "kleben"
                         else "aufziehen."))
    rad_text.append(f"Mitnehmer ({L.mw.schluesselweite:g} mm) auf die Achsen, Räder aufstecken, "
                    f"Radmuttern {L.mw.achse_gewinde} anziehen.")
    schritte.append(Schritt("Räder", rad_text, ["felge", "reifen", "reifen-tpu"]))

    if "karosseriepfosten" in ids:
        schritte.append(Schritt("Karosseriehalter",
                                ["Karosseriepfosten vorn an die Ausleger der Dämpferbrücken schrauben. Die Höhe der "
                                 "Karosserie über die drei Querbohrungen einstellen."],
                                ["karosseriepfosten"]))

    # ------------------------------------------------------------ Einstellen
    km = L.kinematik
    schritte.append(Schritt(
        "Einstellen",
        [f"Bodenfreiheit: {L.z0:g} mm unter der Platte, über die Federvorspannung der Dämpfer einstellen.",
         f"Ausfedern über Droop-Schrauben auf ca. {km.aus_nutz:.0f} mm begrenzen.",
         "Vorspur vorn: 0°. Hinten: 1–2° Vorspur über die Länge der hinteren Spurstangen.",
         "Sturz: 0° bis −1° über die Länge der Sturzstangen.",
         f"Lenkung: Endausschlag am Sender so begrenzen, dass nichts anschlägt (ca. {e.kennwerte['Lenkeinschlag innen / außen']}).",
         "Riemen: so spannen, dass sie sich in der Mitte etwa 2–3 mm eindrücken lassen."],
        []))
    return schritte


def als_markdown(schritte: list[Schritt], name: str) -> str:
    zeilen = [f"# Montageanleitung {name}", ""]
    for i, sch in enumerate(schritte, 1):
        zeilen += [f"## {i}. {sch.titel}", ""] + [f"- {t}" for t in sch.text] + [""]
    return "\n".join(zeilen)
