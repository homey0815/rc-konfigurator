# Architektur

## Grundidee

Kaufteile legen Schnittstellen fest, und gedruckte Teile werden um diese
Schnittstellen herum erzeugt. Die Berechnung läuft immer in dieselbe Richtung:

```
Konfiguration ─► Auflösen ─► Layout ─► Druckteile ─► Prüfungen ─► Stückliste / Export
 (Nutzerwahl)    (Vorgaben,   (alle Lagen   (Generatoren   (Kollision,
                 Kaufteile,    und Maße)     in Fahrzeug-   Druckbett,
                 Verträglich-                koordinaten)   Riemen …)
                 keit)
```

## Ebenen

| Ebene | Ort | Inhalt |
|---|---|---|
| Kaufteil-Bibliothek | `bibliothek/`, `rckonfig/bibliothek/` | 16 Kategorien, Pydantic-Modelle, Querverweise (z. B. Diff → Lager) |
| Maßstab-Vorgaben | `vorgaben/` | Grundmaße und Kaufteil-Vorauswahl je Rolle |
| Druckprofile | `profile/` | Passungszugaben, Bauraum, Dichte |
| Baugruppen | `rckonfig/fahrzeug/baugruppen.py` | erlaubte Bezugsarten (kaufen/drucken/ohne/geplant), Antriebsarten |
| Konfiguration | `rckonfig/fahrzeug/konfig.py` | speichert nur Abweichungen von der Vorgabe; Auflösung + Verträglichkeitsprüfung |
| Layout | `rckonfig/fahrzeug/layout.py` | sämtliche Fahrzeuglogik: Lagen, Riemenwahl, Platz für Akku/Servo/Elektronik, Höhe der Lenkung über den Riemen |
| Lenkgeometrie | `rckonfig/fahrzeug/lenkung.py` | Draufsicht-Simulation Schieber → Spurstange → Lenkhebel, Ackermann-Auslegung, Wendekreis |
| Kinematik | `rckonfig/fahrzeug/kinematik.py` | Frontansicht-Viergelenk, Federweg, Sturz, Bump-Steer (3D), Dämpferübersetzung |
| Druckempfehlung | `rckonfig/fahrzeug/druckempfehlung.py` | Material/Wände/Füllung/Schicht je Druckteil |
| Montage | `rckonfig/fahrzeug/montage.py` | Bauschritte mit zugeordneten Teilen (UI-Reiter, Markdown) |
| Generatoren | `rckonfig/fahrzeug/teile.py`, `rckonfig/generatoren/` | bauen nur nach Layout-Zahlen, keine festen Fahrzeugmaße |
| Aufbau | `rckonfig/fahrzeug/aufbau.py` | Instanzen, Druckausrichtung, Kaufteil-Körper, Kollisionen, Stückliste, Kennwerte |
| Oberfläche | `rckonfig/ui/` | HTTP-Server auf 127.0.0.1, three.js lokal eingebunden |
| Handy-App | `app/` | dieselbe Oberfläche; statt HTTP ein Web-Worker mit Pyodide + OCP.wasm (`rechner.js`, `bruecke.py`), Service Worker für offline, `baue.py` erzeugt `dist/app` |

**Rollen** verbinden Fahrzeug und Bibliothek. Eine Rolle wie „Radlager“
verweist auf eine Kategorie wie „lager“. Dieselbe Kategorie kann mehrere Rollen
haben, etwa auch „Mittelwellenlager“.

## Lenkung

```
Servo ─ Servo-Saver ─ Servostange ─► Lenkschieber (gleitet quer in der Lenkführung)
                                        ├─ Spurstange links  ─► Lenkhebel Achsschenkel links
                                        └─ Spurstange rechts ─► Lenkhebel Achsschenkel rechts
```

Der Ackermann-Anteil wird über den Winkel der Lenkhebel eingestellt
(Lenktrapez). `geometrie_fuer_ackermann` sucht diesen Winkel durch Halbieren,
bis der Soll-Wert bei 20° Innenwinkel erreicht ist. Hinten sitzen dieselben
Teile. Der Schieber wird dort mit einem Stift fixiert, die Spurstangen stellen
die Vorspur ein. Die Lenkung liegt in der Höhe über den Riemen bzw. dem
Differential; die Lenkhebel bekommen dafür einen Steg nach oben, damit die
Spurstangen waagerecht bleiben.

## Kinematik

Eine Ecke wird in der Frontansicht als Viergelenk gerechnet: Querlenker
(Drehachse innen), Achsschenkel (starr) und Sturzstange (fest an der
Dämpferbrücke). Für jeden Querlenkerwinkel ergibt sich die Lage des
Achsschenkels aus einem Kreisschnitt. Die Vorspur folgt aus der Bedingung, dass
die Spurstange ihre Länge behält: der Achsschenkel dreht dafür um die Lenkachse.
Das ist eine geschlossene Lösung `A·cos w + B·sin w = c`, dieselbe Form wie beim
Lenkwinkel.

Beim Auslegen werden der Spurstangen-Innenpunkt (Querlage am Schieber) und die
Höhe des Kugelkopfs am Lenkhebel abwechselnd so gesucht, dass die größte
Vorspuränderung im nutzbaren Federweg minimal wird. Gleichzeitig wird der
Ackermann-Wert gehalten. Das mittlere Sturzstangen-Loch wird per Halbierung auf
die Soll-Sturzänderung gelegt.

Der Dämpfer steht um `k_x + r_Dämpfer + 1,5s` vor der Achse. Seine Querlage
wird so weit außen gewählt, wie es die Draufsicht-Prüfung erlaubt: Rad und
Achsschenkel werden als Rechtecke um den Achsschenkelstift über den ganzen
Lenkeinschlag (+2°) gedreht, der Dämpfer ist ein Kreis. Läuft die Sturzstange
zu dicht am Dämpfer vorbei, wandert ihr Kugelkopf auf die Rückseite der Brücke.

Spannrolle: Durchbiegung h des Trums der Länge c ergibt den Längengewinn
`ΔL = 2·√((c/2)² + h²) − c`; h ist auf 55 % des Abstands der beiden Trume begrenzt.

## Konventionen

- **Einheit:** mm.
- **Fahrzeugkoordinaten:** X nach vorn, Y nach links, Z nach oben. Der Ursprung
  liegt in der Mitte des Radstands am Boden.
- **Referenzinstanz:** Fahrwerksteile werden für vorn links gebaut. Die anderen
  Räder entstehen durch Spiegeln an XZ und Drehen um 180°. Daraus folgt, welche
  Teile identisch sind (z. B. je 2 × Querlenker A/B, 2 × Achsschenkel A, 2 × B).
- **Druckausrichtung** legt der Generator bzw. Aufbau fest. Der Nutzer muss
  nichts drehen.
- **Passungen** stehen nie im Code, sie kommen immer aus dem Druckprofil.
- **Fehler und Hinweise:** `KonfigFehler` bedeutet, das Fahrzeug kann so nicht
  gebaut werden, und alle Gründe werden auf einmal gemeldet. Ein Hinweis
  beschreibt ein Risiko, das der Nutzer beurteilen muss.
- **Einpresstiefe:** Abstand von der Felgenmitte zur Anlagefläche des
  Mitnehmers, positiv nach außen.

## Stand und Plan

- [x] Kaufteil-Bibliothek, 16 Kategorien, Vorlagen, Editor-Schemas, Querverweise
- [x] Maßstab-Vorgaben 1:10 und 1:16 mit Vorauswahl
- [x] Bezug kaufen/drucken je Baugruppe
- [x] Heckantrieb und Allrad mit Riemen, automatische Riemenwahl
- [x] Druckteile: Chassisplatte (mit Teilung), Bulkhead-Wangen und -Brücken,
      Dämpferbrücken, Querlenker, Achsschenkel, Getriebeträger,
      Mittelwellenbock, Riemenscheibe (ein-/zweispurig), Servo- und
      Akkuhalter, Karosseriepfosten, Felgen, TPU-Reifen
- [x] Kollisions- und Druckbettprüfung, Stückliste inkl. Normteile, Kennwerte
- [x] Weboberfläche mit 3D-Vorschau, Teileauswahl, Export, Projekten
- [x] Lenkung: Lenkführung + Lenkschieber (vorn lenkend, hinten als Vorspur fixiert),
      Lenkhebel mit Ackermann-Auslegung, Servohebel-Länge, Einlenk-Kollisionsprüfung
- [x] Kinematik: Federweg, Sturzkurve (3 Löcher), Bump-Steer-Optimierung, Dämpferübersetzung
- [x] Gewichtsverteilung und Schwerpunkt, Ausgleichsgewicht
- [x] Druckempfehlungen je Teil, Montageanleitung, Projektvorlagen
- [x] Allrad: Riemenpaar gemeinsam wählen
- [x] Dämpfer vor dem Achsschenkel: Querlenker A/B mit Ausleger, gekröpfte Dämpferbrücke,
      Draufsicht-Schwenkprüfung gegen Rad und Achsschenkel (Übersetzung 0,54 / 0,45)
- [x] Spannrolle für den vorderen Allrad-Riemen, Radstand-Vorschlag wenn der Weg nicht reicht
- [x] Echte Kaufteile mit Datenblattmaßen, Link und Liste geschätzter Felder
- [x] Handy-App: offline-fähige Web-App (Pyodide + OCP.wasm), Projekte in IndexedDB, Export als ZIP
- [ ] Kardanantrieb mit Kegelrad-Differentialen
- [ ] Gedruckte Differentiale, Dämpfer, Zahnräder
- [ ] Weitere Klassen: Buggy, Crawler (Starrachsen)
- [ ] Festigkeitshinweise je Teil (Wandstärken unter Last)
