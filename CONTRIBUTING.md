# Mitmachen

## Ein Kaufteil hinzufügen

Dafür brauchst du keinen Programmcode.

1. Vorlage aus `bibliothek/_vorlagen/` kopieren, z. B. nach
   `bibliothek/reifen/hersteller-modell-26mm.yaml`.
2. Ausfüllen. Die `id` muss exakt dem Dateinamen entsprechen und darf nur
   Kleinbuchstaben, Ziffern und Bindestriche enthalten.
3. `rckonfig bibliothek pruefen` ausführen. Es zeigt alle Fehler auf einmal.
4. Als Pull Request einreichen. Die automatische Prüfung läuft dann noch einmal.

In VS Code mit der Erweiterung *YAML* (Red Hat) siehst du Tippfehler und fehlende
Felder schon beim Schreiben. Die Schemas sind in `.vscode/settings.json`
eingebunden.

### Regeln für Maße

- **Alles in Millimetern.**
- **Gib ehrlich an, woher die Werte stammen** (`quelle`):
  - `datenblatt`: vom Hersteller veröffentlicht
  - `gemessen`: selbst am echten Teil gemessen. Gerne in `notiz` vermerken, womit
    und wie oft gemessen wurde.
  - `richtwert`: typischer Wert ohne konkretes Teil
- Ein Eintrag pro konkretem Teil. Ein generischer `richtwert`-Eintrag wird nicht
  überschrieben. Lege lieber einen eigenen, gemessenen Eintrag daneben.
- Bei Reifen ist `innendurchmesser` der Durchmesser am Wulstsitz, also das Maß,
  das die Felge außen haben muss.

## Eine neue Kategorie anlegen (Code)

1. In `rckonfig/bibliothek/modelle.py` ein Modell von `Kaufteil` ableiten, mit
   `kategorie: Literal["<name>"]`, und in `KATEGORIEN` eintragen.
2. Den Ordner `bibliothek/<name>/` und eine Vorlage in `_vorlagen/<name>.yaml`
   anlegen.
3. `rckonfig bibliothek schema` ausführen, damit die Editor-Schemas aktuell sind,
   und den Eintrag in `.vscode/settings.json` ergänzen.

## Ein neues Felgendesign anlegen (Code)

Siehe Kopf von `rckonfig/generatoren/felgen_designs.py`. Ein Design ist ein
Parameter-Modell plus eine Funktion, die den Körper zwischen Nabe und Felgenbett
erzeugt. Für die Druckbarkeit gilt: Jedes Design beginnt bei z = 0
(Druckbett).

## Vor dem Einreichen

```
rckonfig bibliothek pruefen
pytest
```
