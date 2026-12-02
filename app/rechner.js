// Rechen-Worker der Handy-App: Python (Pyodide) mit build123d/OpenCascade und dem Konfigurator.
// Alles kommt aus den eigenen Dateien der App – nach dem ersten Start auch ohne Internet.
import { loadPyodide } from "./py/pyodide.mjs";

const t0 = Date.now();
const melde = (text, anteil) => postMessage({ art: "fortschritt", text, anteil, s: (Date.now() - t0) / 1000 });

const basis = new URL(".", self.location).href;
let liste = null; // pakete.json: Pyodide-Pakete und zusätzliche Wheels (beim Bauen der App erzeugt)
let py = null;

async function syncFs(einlesen) {
  await new Promise((ok) => py.FS.syncfs(einlesen, (fehler) => { if (fehler) console.warn("syncfs", fehler); ok(); }));
}

async function start() {
  liste = await (await fetch(basis + "pakete.json")).json();
  melde("Python wird geladen …", 0.05);
  py = await loadPyodide({ indexURL: basis + "py/" });
  melde("Rechenbibliotheken werden geladen …", 0.2);
  await py.loadPackage(liste.pyodide, { messageCallback: () => {} });
  melde("CAD-Kern wird installiert …", 0.55);
  const mp = py.pyimport("micropip");
  await mp.install.callKwargs(liste.wheels.map((w) => basis + "wheels/" + w), { deps: false });
  melde("Konfigurator wird entpackt …", 0.7);
  const zip = await (await fetch(basis + "rc.zip")).arrayBuffer();
  py.FS.mkdirTree("/rc");
  py.unpackArchive(zip, "zip", { extractDir: "/rc" });
  // Eigene Projekte dauerhaft im Browser-Speicher (IndexedDB) ablegen
  py.FS.mkdirTree("/eigene");
  py.FS.mount(py.FS.filesystems.IDBFS, {}, "/eigene");
  await syncFs(true);
  melde("CAD-Kern startet …", 0.75);
  py.runPython(`
import sys, os, shutil
sys.path.insert(0, "/rc")
os.environ["RCKONFIG_WURZEL"] = "/rc"
os.chdir("/rc")
os.makedirs("/eigene/projekte", exist_ok=True)
for f in os.listdir("/rc/projekte"):
    if not os.path.exists("/eigene/projekte/" + f):
        shutil.copy("/rc/projekte/" + f, "/eigene/projekte/" + f)
shutil.rmtree("/rc/projekte")
os.symlink("/eigene/projekte", "/rc/projekte")
import build123d
`);
  melde("Fahrzeug-Logik wird geladen …", 0.9);
  py.runPython(await (await fetch(basis + "bruecke.py")).text());
  await syncFs(false);
  melde("bereit", 1);
  return py;
}

let bereit = null;
self.onmessage = async (ev) => {
  const { id, art, pfad, daten, schluessel } = ev.data;
  try {
    bereit = bereit || start();
    await bereit;
    if (art === "api") {
      const antwort = py.globals.get("rufe")(pfad, JSON.stringify(daten ?? null));
      const ergebnis = JSON.parse(antwort);
      if (pfad === "/api/projekt" && daten) await syncFs(false);
      let zip = null;
      if (pfad === "/api/export" && ergebnis.ok) {
        const roh = py.globals.get("letztes_zip")();
        zip = roh.toJs();
        roh.destroy();
        ergebnis.zip = zip.buffer;
      }
      postMessage({ art: "antwort", id, ergebnis }, zip ? [zip.buffer] : []);
    } else if (art === "bytes") {
      const roh = py.globals.get("mesh_bytes")(schluessel);
      const puffer = roh ? roh.toJs().buffer : new ArrayBuffer(0);
      roh?.destroy();
      postMessage({ art: "antwort", id, ergebnis: puffer }, [puffer]);
    } else if (art === "start") {
      postMessage({ art: "antwort", id, ergebnis: true });
    }
  } catch (fehler) {
    postMessage({ art: "fehler", id, text: String(fehler) });
  }
};
