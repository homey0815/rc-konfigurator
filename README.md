# RC-Konfigurator

Erzeugt druckfertige Teile für selbstgebaute RC-Chassis, und zwar passend zu den
Kaufteilen, die du vorher auswählst. Du legst fest, welcher Reifen, welcher
Mitnehmer und welcher Drucker. Das Programm rechnet daraus die Geometrie und
liefert STEP, 3MF und STL.

Alles läuft offline. Die Teiledaten liegen als einfache YAML-Dateien im Ordner
`bibliothek/` und lassen sich ohne Programmierkenntnisse ergänzen.

**Stand 0.1:** Felgen-Generator und Kalibrierkörper. Als Referenzklasse dient der
1:10-Tourenwagen. Weitere Module folgen (siehe `docs/architektur.md`).

## Schnellstart (Windows)

**`start.bat` doppelklicken.** Beim ersten Start legt die Datei eine eigene
Python-Umgebung im Ordner `.venv` an und installiert alles. Das dauert einige
Minuten. Danach öffnet sich ein Menü für Felgen, Toleranztest, Bibliothek und
Ausgabeordner. Voraussetzung ist Python 3.10 oder neuer (empfohlen 3.12). Wenn
Python fehlt, sagt dir die Datei, wie du es installierst.

## Einrichten von Hand (VS Code)

```powershell
cd rc-konfigurator
python -m venv .venv
.venv\Scripts\activate
pip install -e ".[dev]"
rckonfig bibliothek pruefen
```

Für die 3D-Vorschau in VS Code zusätzlich `pip install -e ".[vorschau]"` und die
Erweiterung *OCP CAD Viewer* installieren (VS Code schlägt sie beim Öffnen des
Ordners vor). Danach `vorschau.py` ausführen.

## Benutzung

```powershell
# Was ist in der Bibliothek?
rckonfig bibliothek liste

# Felge aus einer Konfiguration erzeugen -> Ordner ausgabe/
rckonfig felge konfigurationen/felge_tourenwagen_5speichen.yaml

# Kalibrierkörper für dein Druckprofil
rckonfig toleranztest --mitnehmer generisch-sechskant-12mm-5mm --profil x2d-petg-04
```

Eine Felgen-Konfiguration ist eine kurze YAML-Datei:

```yaml
name: tourenwagen_5speichen_et3
reifen: generisch-tourenwagen-26mm-gummi
mitnehmer: generisch-sechskant-12mm-5mm
druckprofil: x2d-petg-04
einpresstiefe: 3.0
design:
  typ: speichen      # speichen | lochscheibe | vollscheibe
  anzahl: 5
  breite: 5.0
  breite_aussen: 7.0
```

Neben den CAD-Dateien landet eine `.json` mit allen Kennwerten (Taschenmaß,
Gewicht, Lage der Anlagefläche …) und den Hinweisen der Prüfung im Ausgabeordner.

## Erster Durchlauf: Drucker kalibrieren

Die Passungen im Druckprofil sind am Anfang nur Startwerte. So kalibrierst du:

1. `rckonfig toleranztest ...` ausführen und die 3MF in Bambu Studio drucken.
2. Den echten Mitnehmer in die Sechskant-Taschen stecken. Die beste Tasche ist
   die, in die er leicht saugend hineingeht, ohne zu wackeln. Die Achse genauso
   in den Bohrungen probieren.
3. Die eingravierten Werte in `profile/<dein-profil>.yaml` bei
   `spiel_sechskant` und `spiel_bohrung` eintragen und `status: kalibriert` setzen.

Jedes eigene Material bzw. jede Düse bekommt ein eigenes Profil.

## Druckhinweise Felge

Die Felge wird schon so ausgerichtet erzeugt, wie sie gedruckt wird: Sichtseite
unten, ohne Stützen. Das innere Horn hat dafür eine 45°-Fase. Für Felgen sind
4 Wandlinien und 40 % Füllung ein guter Start.

## Ordner

```
bibliothek/<kategorie>/<id>.yaml   Kaufteile (eine Datei pro Teil)
bibliothek/_vorlagen/              Vorlagen zum Kopieren
profile/                           Druckprofile mit Passungszugaben
konfigurationen/                   Beispiel-Konfigurationen
schema/                            JSON-Schemas (Editor prüft YAML beim Tippen)
rckonfig/                          Programmcode
docs/architektur.md                Aufbau und Konventionen
```

Kaufteile beitragen: siehe [CONTRIBUTING.md](CONTRIBUTING.md).
