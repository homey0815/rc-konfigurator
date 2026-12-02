# Architektur

## Grundidee

Kaufteile legen Schnittstellen fest, und gedruckte Teile werden um diese
Schnittstellen herum erzeugt. Die Berechnung läuft immer in dieselbe Richtung:

```
Kaufteile (fest)  ->  abgeleitete Maße  ->  Druckteile  ->  Prüfungen  ->  Export
```

Beispiel Felge: Reifen → Wulstsitz/Breite → Felgenbett. Mitnehmer → Tasche und
Achsbohrung. Druckprofil → Passungszugaben. Design → Speichen.

## Drei Datenebenen

| Ebene | Ort | Wer pflegt |
|---|---|---|
| Kaufteile | `bibliothek/<kategorie>/*.yaml` | alle, auch ohne Code |
| Druckprofile | `profile/*.yaml` | jeder für seinen Drucker |
| Konfigurationen | `konfigurationen/*.yaml` (bzw. später die Oberfläche) | Nutzer |

Die Schemas werden aus den Pydantic-Modellen erzeugt (`rckonfig bibliothek
schema`). Ein Test stellt sicher, dass die eingecheckten Schemas aktuell sind.

## Konventionen

- **Einheit:** mm.
- **Ausrichtung:** Jedes Druckteil wird so erzeugt, wie es auf dem Druckbett
  liegt (z = Druckrichtung). Der Generator ist für die stützfreie Druckbarkeit
  verantwortlich, nicht der Nutzer.
- **Passungen** stehen nie fest im Code, sondern kommen immer aus dem
  Druckprofil.
- **Prüfungen** unterscheiden zwei Fälle: Ein *Fehler* (`ValueError`) bricht ab,
  wenn das Teil nicht funktionieren kann. Ein *Hinweis* meldet ein Risiko, das du
  selbst beurteilen musst.
- **Einpresstiefe:** Abstand Felgenmitte → Anlagefläche des Mitnehmers, positiv
  nach außen (wie beim echten Auto).

## Module: Stand und Plan

- [x] Kaufteil-Bibliothek mit Prüfung und Editor-Schemas
- [x] Druckprofile und Kalibrierkörper
- [x] Felgen-Generator (Speichen, Lochscheibe, Vollscheibe)
- [ ] Reifen-Generator (TPU-Reifen) – macht den Reifen vom Kaufteil zum Druckteil
- [ ] Achsschenkel / C-Hub (Lager, Mitnehmer, Lenkhebel)
- [ ] Querlenker, Dämpferbrücken
- [ ] Chassisplatte mit Halterungen für Motor, Servo, Akku und Elektronik
- [ ] Fahrzeug-Ebene: Radstand, Spur, Klasse → ruft die Module auf, Kollisions-
      und Bauraumprüfung, Stückliste, Übersetzungsrechnung
- [ ] Lokale Weboberfläche mit 3D-Vorschau
