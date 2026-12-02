"""3D-Vorschau in VS Code (Erweiterung 'OCP CAD Viewer' muss laufen).

Ändere die Konfiguration unten und führe die Datei erneut aus.
"""
from ocp_vscode import show

from rckonfig.bibliothek import Bibliothek
from rckonfig.generatoren import FelgenKonfig, felge_aus_bibliothek

konfig = FelgenKonfig(
    reifen="generisch-tourenwagen-26mm-gummi",
    mitnehmer="generisch-sechskant-12mm-5mm",
    druckprofil="x2d-petg-04",
    einpresstiefe=3.0,
    design={"typ": "speichen", "anzahl": 5, "breite": 5.0, "breite_aussen": 7.0},
)
ergebnis = felge_aus_bibliothek(konfig, Bibliothek.laden())
for hinweis in ergebnis.hinweise:
    print("!", hinweis)
show(ergebnis.teil)
