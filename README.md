# RC-Konfigurator

Konstruiert ein komplettes RC-Chassis zum Selberbauen. Du wählst Maßstab,
Antrieb und Kaufteile und legst für jede Baugruppe fest, ob sie gekauft oder
gedruckt wird. Das Programm berechnet daraus alle Druckteile passend zu den
Kaufteilen und liefert sie druckfertig, zusammen mit der Einkaufsliste.

Alles läuft offline auf deinem Rechner.

## Schnellstart (Windows)

**`start.bat` doppelklicken.**

- **Beim ersten Start** wird eine eigene Python-Umgebung im Ordner `.venv`
  eingerichtet. Das dauert ein paar Minuten.
- **Danach** öffnet sich der Konfigurator im Browser. Das schwarze Fenster
  muss offen bleiben, solange du arbeitest.

Du brauchst Python 3.10 oder neuer, empfohlen ist 3.12. Wenn Python fehlt,
erklärt die Datei, wie du es installierst. Für Felgen-Einzelteile, den
Toleranztest und die Bibliotheksprüfung gibt es zusätzlich ein Konsolenmenü:
`konsole.bat`.

## Handy-App (Android, offline)

Der Konfigurator läuft auch als App direkt auf dem Handy – ohne PC und ohne Server.
Python, build123d und der CAD-Kern OpenCascade laufen dabei als WebAssembly im Browser
(Projekte Pyodide und OCP.wasm). Es ist derselbe Code wie am PC.

1. Die App liegt als Web-App auf GitHub Pages (siehe unten). Adresse in **Chrome auf dem
   Handy** öffnen.
2. Beim ersten Start lädt sie ihre Rechenteile (ca. 75 MB, einmalig – am besten im WLAN).
3. Chrome-Menü (⋮) → **„App installieren“** bzw. „Zum Startbildschirm hinzufügen“.
   Ab dann startet sie wie eine normale App und läuft **ohne Internet**.

Bedienung: oben zwischen **Einstellen** und **Ansehen & Export** wechseln. Der Export
erzeugt eine ZIP-Datei (3MF/STEP/STL, Stückliste, Montageanleitung), die im Download-Ordner
landet oder über **Teilen** direkt an Bambu Handy, Google Drive o. Ä. geht. Gespeicherte
Projekte bleiben im Speicher der App.

Ein Start dauert auf dem PC etwa 30 Sekunden, auf dem Handy rechne mit ca. einer Minute;
eine Neuberechnung danach einige Sekunden.

**Veröffentlichen:** Der Workflow `.github/workflows/app.yml` baut die App bei jedem Push mit
`python app/baue.py` und stellt sie auf GitHub Pages bereit (einmalig: Repository → Settings →
Pages → Source „GitHub Actions“). Lokal testen: `python app/baue.py`, dann
`python -m http.server -d dist/app` und `http://localhost:8000` öffnen.

## So arbeitest du damit

Links gehst du fünf Schritte durch. Rechts siehst du sofort das ganze Fahrzeug
in 3D. Zum Einstieg öffnest du am besten eine Vorlage über *Öffnen …*:
Tourenwagen mit Allrad, Drifter mit Heckantrieb oder 1:16 für Einsteiger.

1. **Grundparameter:** Maßstab, Antrieb, Drucker. Bei einem Wechsel des
   Maßstabs werden die Kaufteile automatisch auf die Vorauswahl für diesen
   Maßstab gesetzt. Radstand, Spur und Bodenfreiheit kannst du überschreiben,
   leer lassen heißt Vorgabe.
2. **Bauweise:** Für jede Baugruppe *Kaufen* oder *Drucken*, also Reifen (TPU),
   Felgen, Riemenscheibe und Karosseriehalter. Was noch nicht wählbar ist, ist
   als „in Planung“ ausgegraut.
3. **Kaufteile:** Die Listen zeigen nur Teile für den gewählten Maßstab. Mit
   einem Haken siehst du auch die anderen. Riemenlängen und Antriebswellen
   wählt das Programm selbst passend aus.
4. **Räder:** Felgendesign und Einpresstiefe, Reifenprofil.
5. **Lenkung & Fahrwerk:** Soll-Einschlag, Ackermann-Anteil, Servoweg und die
   gewünschte Sturzänderung beim Einfedern. Das Programm legt den Winkel der
   Lenkhebel so aus, dass der gewünschte Ackermann-Wert herauskommt, und
   berechnet die Länge des Servohebels (Servo-Saver). Es wählt die Höhe der
   Sturzstange und die Lage der Spurstangen so, dass sich die Vorspur beim
   Federn kaum ändert (Bump-Steer). Außerdem prüft es, ob Rad und Achsschenkel
   beim vollen Einschlag irgendwo anstoßen.

Unten findest du fünf Reiter:

- **Druckteile & Export:** Per Häkchen wählst du, welche Teile du drucken
  willst, dann den Zielordner und die Formate. Mit „Alle Teile in einer 3MF“
  bekommst du alles in einer Datei für Bambu Studio, dort mit *Anordnen*
  verteilen. Ein Klick auf eine Zeile hebt das Teil in der 3D-Ansicht hervor.
  Jede Zeile zeigt die empfohlene Druckeinstellung (Material, Wände, Füllung,
  Schichthöhe).
- **Einkaufsliste:** Kaufteile mit Herkunft der Maße, dazu Normteile wie
  Schrauben, Stifte und Gestänge mit berechneten Längen.
- **Montage:** Schritt-für-Schritt-Anleitung. Die 3D-Ansicht blendet die Teile
  des aktuellen Schritts hervorgehoben ein, spätere bleiben ausgeblendet.
- **Prüfung:** Kollisionen, Hinweise und alles, was nicht zusammenpasst.
- **Kennwerte:** Übersetzung, theoretische Höchstgeschwindigkeit, Gewicht und
  Gewichtsverteilung, Schwerpunkthöhe, Riemen, Lenkung, Federweg,
  Dämpferübersetzung. Dazu ein Diagramm, wie sich Sturz und Vorspur über den
  Federweg ändern.

Der Export schreibt neben den Druckdateien immer `stueckliste.md`,
`stueckliste.csv` (für Excel), `montageanleitung.md` und `projekt.yaml`.

Mit *Speichern* landet das Projekt in `projekte/<name>.yaml`. Über *Öffnen*
holst du es zurück. Zum Weitergeben an einen Freund schickst du einfach diese
Datei.

## Was der Konfigurator prüft

- Passen die Kaufteile zueinander? Zum Beispiel Ritzel zu Hauptzahnrad
  (Modul) und Motorwelle, Riemen zur Diff-Riemenscheibe, Felge zum Mitnehmer,
  Regler zur Zellenzahl des Akkus.
- Passt das Layout? Ist die Spur breit genug, passt das Differential über die
  Platte, ist der Akku zu lang, ist die Motorwelle lang genug?
- Überschneiden sich Kaufteile und Druckteile? Geprüft werden Akku, Motor,
  Servo, Elektronik, Zahnräder, Riemen und Räder.
- Passt jedes Teil aufs Druckbett? Zu lange Chassisplatten werden automatisch
  geteilt und bekommen einen Verbinder.
- Riemen: Aus den lieferbaren Längen wird eine passende gewählt, und die
  Mittelwelle wird danach platziert.
- Lenkung: Ackermann, Einschlag innen und außen, Wendekreis, Servohebel. Dazu
  wird Rad und Achsschenkel schrittweise eingelenkt und gegen Querlenker,
  Dämpfer, Bulkhead und Lenkführung geprüft.
- Fahrwerk: Federweg bis Dämpferanschlag und bis die Platte aufsetzt,
  Dämpferübersetzung, Sturzänderung für alle drei Löcher der Sturzstange,
  Bump-Steer, empfohlene Ausfederbegrenzung.
- Gewicht: Verteilung vorn/hinten und links/rechts, bei Schieflage mit
  Vorschlag für ein Ausgleichsgewicht.
- Allrad: Vorderer und hinterer Riemen werden als Paar gewählt, sodass beide
  zur selben Lage der Mittelwelle passen.

### So funktioniert die Lenkung

Ein Lenkschieber gleitet quer in einer gedruckten Lenkführung hinter dem
vorderen Bulkhead. Das Servo schiebt ihn über Servo-Saver und Servostange. Vom
Schieber gehen die Spurstangen zu den Lenkhebeln an den Achsschenkeln. Wie
stark das kurveninnere Rad mehr einlenkt (Ackermann), bestimmt der Winkel der
Lenkhebel.

Hinten sitzt dieselbe Führung mit demselben Schieber. Dort wird der Schieber
mit einem Stift durch das mittlere Loch festgesetzt, und die Spurstangen
stellen die Vorspur ein. So gibt es nur zwei verschiedene Lenkteile. Führung
und Lenkhebel liegen so hoch, dass die Riemen darunter durchlaufen.

### So funktioniert das Fahrwerk

Vorn wie hinten: unten ein Querlenker, oben eine einstellbare Sturzstange zur
Dämpferbrücke. Die Brücke hat drei Löcher für die Sturzstange. Das mittlere
ergibt die gewünschte Sturzänderung, die anderen etwas mehr bzw. weniger, für
spätere Abstimmung. Die Spurstangen sitzen dort, wo sie beim Einfedern
denselben Bogen beschreiben wie der Lenkhebel. So bleibt die Vorspur beim
Federn praktisch konstant (1:10: unter 0,1°).

Die Dämpfer stehen vor den Achsschenkeln (an der Hinterachse dahinter). Der
Querlenker hat dafür einen Ausleger nach vorn, die Dämpferbrücke oben einen
unter 45° gekröpften Ausleger, an dessen Rückseite der Dämpfer hängt. So sitzt
der Dämpferfuß weit außen am Querlenker; der Abstand zum einlenkenden Rad wird
in der Draufsicht über den ganzen Lenkeinschlag geprüft. Dämpferübersetzung:
ca. 0,54 (1:10) bzw. 0,45 (1:16). Weil die Ausleger nach vorn zeigen, gibt es
Querlenker A und B (wie bei den Achsschenkeln).

Bei Allrad sitzt die Mittelwelle genau passend für den hinteren Riemen. Der
vordere Riemen wird etwas länger gewählt; eine Spannrolle (zwei Kugellager auf
einer Schraube, Halter mit senkrechtem Langloch) drückt das obere Trum nach
unten. Reicht der Weg nicht, schlägt das Programm einen um 1–2 mm geänderten
Radstand vor, mit dem es passt.

## Ehrlicher Stand (0.6)

- **Die Vorauswahl nutzt jetzt echte Kaufteile** (Hobbywing, Gens ace, Hitec,
  Tamiya, Austar, Lager mit Normbezeichnung) mit Maßen aus Datenblättern und
  Link zum Hersteller oder Händler. Was das Datenblatt nicht nennt (z. B.
  Lochabstand am Motor, Laschenmaße am Servo), steht in der Einkaufsliste als
  „geschätzt“ – genau diese Maße vor dem Druck nachmessen. Antriebsteile
  (Ritzel, Hauptzahnrad, Diff, Riemen, Antriebswellen) und der Großteil von 1:16
  sind weiterhin generische Richtwerte.
- **Die Geometrie ist ein schlüssiger Entwurf, aber nicht fahrerprobt.**
  Lenkung und Kinematik sind starr gerechnet, also ohne Spiel und
  Nachgiebigkeit. Die Festigkeit der Teile ist nicht berechnet; die
  Druckempfehlungen sind Erfahrungswerte.
- **Dämpferlängen der Tamiya-Dämpfer** stammen aus Herstellerangaben relativ
  zueinander und Nutzermessungen, nicht aus einer Maßzeichnung.
- **Das Druckprofil ist unkalibriert, bis du den Toleranztest gemacht hast**
  (`konsole.bat` → Toleranztest).
- **Noch nicht gebaut:** Kardanantrieb sowie gedruckte Differentiale und
  Dämpfer. Für den Kardan fehlen belastbare Kaufteil-Daten (Kegelrad-Diffs mit
  Gehäusemaßen, Kardanwellen mit Längen) – ohne die würde das Programm nur
  raten. Sie sind in der Oberfläche als „in Planung“ sichtbar. Den Servo-Saver
  kaufst du. Das Programm sagt dir, in welchem Abstand der Kugelkopf sitzen
  muss.

## Ohne Oberfläche (Kommandozeile)

```powershell
.venv\Scripts\activate
rckonfig ui                                   # Oberfläche
rckonfig fahrzeug projekte\vorlage-tourenwagen-allrad.yaml --formate 3mf,sammel
rckonfig fahrzeug projekte\vorlage-1-16-einsteiger.yaml --nur querlenker,felge
rckonfig felge konfigurationen\felge_tourenwagen_5speichen.yaml
rckonfig toleranztest --mitnehmer generisch-sechskant-12mm-5mm --profil x2d-petg-04
rckonfig bibliothek pruefen
```

## Ordner

```
start.bat / konsole.bat            Start per Doppelklick
bibliothek/<kategorie>/<id>.yaml   Kaufteile, eine Datei pro Teil (16 Kategorien)
bibliothek/_vorlagen/              Vorlage je Kategorie zum Kopieren
vorgaben/<maßstab>.yaml            Grundmaße und Kaufteil-Vorauswahl je Maßstab
profile/                           Druckprofile mit Passungszugaben und Bauraum
projekte/                          gespeicherte Fahrzeuge
konfigurationen/                   Einzel-Felgen für die Konsole
ausgabe/                           Exporte (Standard-Zielordner)
schema/                            JSON-Schemas, VS Code prüft YAML beim Tippen
rckonfig/                          Programmcode
docs/architektur.md                Aufbau, Konventionen, Plan
```
