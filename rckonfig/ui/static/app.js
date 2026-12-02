// RC-Konfigurator – Oberfläche. Läuft komplett lokal: am PC mit dem eigenen Server, in der
// Handy-App mit Python im Browser (window.RC_TRANSPORT, siehe app/transport.js).
import * as THREE from "three";
import { OrbitControls } from "./vendor/OrbitControls.js";

const APP = window.RC_TRANSPORT || null; // gesetzt in der Handy-App

// ------------------------------------------------------------------ Zustand
const STANDARD = () => ({
  name: "mein-rc-auto",
  massstab: "1:10",
  antrieb: "heck_riemen",
  druckprofil: "x2d-petg-04",
  radstand: null, spur: null, bodenfreiheit: null,
  bezug: {},
  kaufteile: {},
  felge: { einpresstiefe: 3.0, design: { typ: "speichen", anzahl: 5, breite: 5.0, breite_aussen: 7.0 } },
  reifen: { aussendurchmesser: null, profil: "rillen", rillen: 3 },
  lenkung: { einschlag: 30, ackermann: 100, servo_weg: 35 },
  fahrwerk: { sturz_aenderung: -1.0 },
});

const z = {
  stamm: null,
  konfig: STANDARD(),
  ergebnis: null,
  abgewaehlt: new Set(),
  alleMassstaebe: false,
  markiert: null,
  letzterExport: null,
};

// ------------------------------------------------------------------ Helfer
const $ = (id) => document.getElementById(id);
function h(tag, attrs = {}, ...kinder) {
  const el = document.createElement(tag);
  for (const [k, v] of Object.entries(attrs || {})) {
    if (v === null || v === undefined || v === false) continue;
    if (k === "class") el.className = v;
    else if (k.startsWith("on")) el.addEventListener(k.slice(2), v);
    else if (k === "selected") { el.setAttribute("selected", ""); el.selected = true; }
    else if (k === "checked" || k === "disabled" || k === "value") el[k] = v;
    else el.setAttribute(k, v === true ? "" : v);
  }
  for (const kind of kinder.flat()) {
    if (kind === null || kind === undefined || kind === false) continue;
    el.append(kind instanceof Node ? kind : document.createTextNode(String(kind)));
  }
  return el;
}
const leeren = (el) => { while (el.firstChild) el.removeChild(el.firstChild); return el; };

async function api(pfad, daten) {
  if (APP) return APP.api(pfad, daten);
  const r = await fetch(pfad, daten === undefined ? {} : {
    method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(daten),
  });
  if (!r.ok && r.headers.get("content-type")?.includes("json") === false) throw new Error(`HTTP ${r.status}`);
  return r.json();
}

let toastTimer;
function toast(text) {
  const t = $("toast");
  t.textContent = text;
  t.classList.add("an");
  clearTimeout(toastTimer);
  toastTimer = setTimeout(() => t.classList.remove("an"), 2600);
}

function speichernLokal() {
  try { localStorage.setItem("rckonfig.konfig", JSON.stringify(z.konfig)); } catch { /* egal */ }
}
function ladenLokal() {
  try {
    const roh = localStorage.getItem("rckonfig.konfig");
    return roh ? JSON.parse(roh) : null;
  } catch { return null; }
}

const vorgabe = () => z.stamm.massstaebe.find((m) => m.massstab === z.konfig.massstab) || z.stamm.massstaebe[0];
const bezug = (id) => z.konfig.bezug[id] || z.stamm.baugruppen.find((b) => b.id === id).standard;
const teilNach = (kat, id) => (z.stamm.kaufteile[kat] || []).find((t) => t.id === id);

// ------------------------------------------------------------------ Änderungen
let rechenTimer;
function geaendert({ neuZeichnen = true } = {}) {
  speichernLokal();
  if (neuZeichnen) zeichneSchritte();
  clearTimeout(rechenTimer);
  rechenTimer = setTimeout(berechnen, 450);
}

// ------------------------------------------------------------------ Schritt 1
function zahlFeld(label, wert, platzhalter, setzen, einheit = "mm", schritt = "1") {
  return h("div", { class: "feld" },
    h("label", {}, label),
    h("div", { class: "einheit" },
      h("input", {
        type: "number", step: schritt, value: wert ?? "", placeholder: platzhalter,
        onchange: (e) => { const v = e.target.value; setzen(v === "" ? null : Number(v)); geaendert({ neuZeichnen: false }); },
      }),
      h("span", {}, einheit)));
}

function zeichneGrund() {
  const s = leeren($("s-grund"));
  const v = vorgabe();
  s.append(
    h("div", { class: "feld" }, h("label", {}, "Maßstab"),
      h("select", {
        onchange: (e) => {
          z.konfig.massstab = e.target.value;
          z.konfig.kaufteile = {};
          z.konfig.radstand = z.konfig.spur = z.konfig.bodenfreiheit = null;
          z.konfig.reifen.aussendurchmesser = null;
          toast(`Kaufteile auf die Vorauswahl für ${e.target.value} gesetzt`);
          geaendert();
        },
      }, z.stamm.massstaebe.map((m) => h("option", { value: m.massstab, selected: m.massstab === z.konfig.massstab }, m.name)))),
    v.notiz ? h("p", { class: "hilfe" }, v.notiz) : null,
    h("div", { class: "zwischentitel" }, "Antrieb"),
    h("div", { class: "karten" }, z.stamm.antriebe.map((a) =>
      h("label", { class: `karte ${a.id === z.konfig.antrieb ? "aktiv" : ""} ${a.verfuegbar ? "" : "aus"}`, title: a.verfuegbar ? "" : "In Planung" },
        h("input", {
          type: "radio", name: "antrieb", checked: a.id === z.konfig.antrieb, disabled: !a.verfuegbar,
          onchange: () => { z.konfig.antrieb = a.id; geaendert(); },
        }),
        h("span", {}, h("b", {}, a.name + (a.verfuegbar ? "" : " – in Planung")), h("small", {}, a.beschreibung))))),
    h("div", { class: "zwischentitel" }, "Maße (leer = Vorgabe)"),
    zahlFeld("Radstand", z.konfig.radstand, `${v.radstand} (Vorgabe)`, (x) => (z.konfig.radstand = x)),
    zahlFeld("Spur", z.konfig.spur, `${v.spur} (Vorgabe)`, (x) => (z.konfig.spur = x)),
    zahlFeld("Bodenfreiheit", z.konfig.bodenfreiheit, `${v.bodenfreiheit} (Vorgabe)`, (x) => (z.konfig.bodenfreiheit = x), "mm", "0.5"),
    h("div", { class: "feld" }, h("label", {}, "Drucker"),
      h("select", { onchange: (e) => { z.konfig.druckprofil = e.target.value; geaendert({ neuZeichnen: false }); } },
        z.stamm.profile.map((p) => h("option", { value: p.id, selected: p.id === z.konfig.druckprofil },
          `${p.name}${p.status === "kalibriert" ? "" : " (unkalibriert)"}`)))),
  );
}

// ------------------------------------------------------------------ Schritt 2
const BEZUG_NAMEN = { kaufen: "Kaufen", drucken: "Drucken", ohne: "Ohne" };
function zeichneBauweise() {
  const s = leeren($("s-bauweise"));
  const waehlbar = z.stamm.baugruppen.filter((b) => b.optionen.length > 1 || b.geplant.length);
  for (const b of waehlbar) {
    const aktuell = bezug(b.id);
    const alle = [...b.optionen, ...b.geplant];
    s.append(h("div", { class: "bauweise-zeile" },
      h("div", {}, b.name, b.beschreibung ? h("small", {}, b.beschreibung) : null),
      h("div", { class: "segment" }, alle.map((o) => h("button", {
        class: o === aktuell ? "aktiv" : "",
        disabled: b.geplant.includes(o),
        title: b.geplant.includes(o) ? "In Planung" : "",
        onclick: () => { z.konfig.bezug[b.id] = o; geaendert(); },
      }, BEZUG_NAMEN[o] || o)))));
  }
  const immer = z.stamm.baugruppen.filter((b) => b.optionen.length === 1 && !b.geplant.length && b.optionen[0] === "drucken");
  s.append(h("div", { class: "immer" }, "Immer gedruckt: " + immer.map((b) => b.name).join(", ")));
}

// ------------------------------------------------------------------ Schritt 3
function benoetigteRollen() {
  if (z.ergebnis?.ok) return z.ergebnis.rollen;
  return z.stamm.rollen.filter((r) => !r.bedingung || bezug(r.bedingung[0]) === r.bedingung[1]).map((r) => r.rolle);
}

function zeichneKaufteile() {
  const s = leeren($("s-kaufteile"));
  s.append(h("label", { class: "schalter" },
    h("input", { type: "checkbox", checked: z.alleMassstaebe, onchange: (e) => { z.alleMassstaebe = e.target.checked; zeichneKaufteile(); } }),
    `Auch Teile anderer Maßstäbe zeigen`));
  const v = vorgabe();
  const gewaehlt = z.ergebnis?.ok ? z.ergebnis.gewaehlt : {};
  for (const rolle of benoetigteRollen()) {
    const r = z.stamm.rollen.find((x) => x.rolle === rolle);
    if (!r) continue;
    const alle = z.stamm.kaufteile[r.kategorie] || [];
    const passend = alle.filter((t) => z.alleMassstaebe || t.massstab.includes(z.konfig.massstab));
    const eigen = z.konfig.kaufteile[rolle] || "";
    const vorId = v.kaufteile[rolle];
    const vor = teilNach(r.kategorie, vorId);
    const wirksam = teilNach(r.kategorie, eigen || gewaehlt[rolle] || vorId);
    const optionen = [h("option", { value: "", selected: !eigen }, vor ? `Vorauswahl: ${vor.name}` : "Vorauswahl")];
    for (const t of passend) {
      const fremd = !t.massstab.includes(z.konfig.massstab) ? ` [${t.massstab.join(", ")}]` : "";
      optionen.push(h("option", { value: t.id, selected: t.id === eigen }, t.name + fremd));
    }
    s.append(h("div", { class: "rolle" },
      h("label", {}, h("span", {}, r.name), wirksam ? h("span", { class: `abzeichen ${wirksam.quelle}` }, wirksam.quelle) : null),
      h("select", {
        onchange: (e) => {
          if (e.target.value) z.konfig.kaufteile[rolle] = e.target.value; else delete z.konfig.kaufteile[rolle];
          geaendert();
        },
      }, optionen),
      wirksam ? h("div", { class: "info" }, wirksam.info,
        wirksam.link ? [" · ", h("a", { href: wirksam.link, target: "_blank", rel: "noopener" }, "Produktseite")] : null) : null,
      wirksam?.geschaetzt?.length ? h("div", { class: "info geschaetzt" }, `geschätzt: ${wirksam.geschaetzt.join(", ")}`) : null,
      rolle === "riemen" ? h("div", { class: "info" }, "Die Länge wird automatisch passend gewählt.") : null));
  }
  s.append(h("p", { class: "hilfe" },
    "„Richtwert“ heißt: typisches Maß, nicht an einem echten Teil gemessen. Eigene Teile legst du in bibliothek/ an."));
}

// ------------------------------------------------------------------ Schritt 4
function zeichneRaeder() {
  const s = leeren($("s-raeder"));
  const v = vorgabe();
  const f = z.konfig.felge, r = z.konfig.reifen;
  if (bezug("felgen") === "drucken") {
    const d = f.design;
    s.append(h("div", { class: "zwischentitel" }, "Felge (gedruckt)"),
      zahlFeld("Einpresstiefe", f.einpresstiefe, "3", (x) => (f.einpresstiefe = x ?? 0), "mm", "0.5"),
      h("div", { class: "feld" }, h("label", {}, "Design"),
        h("div", { class: "segment" }, [["speichen", "Speichen"], ["lochscheibe", "Löcher"], ["vollscheibe", "Voll"]].map(([typ, name]) =>
          h("button", {
            class: d.typ === typ ? "aktiv" : "",
            onclick: () => {
              f.design = typ === "speichen" ? { typ, anzahl: 5, breite: 5.0, breite_aussen: 7.0 }
                : typ === "lochscheibe" ? { typ, anzahl: 6 } : { typ };
              geaendert();
            },
          }, name)))));
    if (d.typ === "speichen" || d.typ === "lochscheibe") {
      s.append(zahlFeld("Anzahl", d.anzahl, "", (x) => (d.anzahl = x ?? 5), "", "1"));
    }
    if (d.typ === "speichen") {
      s.append(zahlFeld("Breite innen", d.breite, "", (x) => (d.breite = x ?? 4), "mm", "0.5"),
        zahlFeld("Breite außen", d.breite_aussen, "", (x) => (d.breite_aussen = x), "mm", "0.5"));
    }
    s.append(h("p", { class: "hilfe" }, "Positive Einpresstiefe: Rad sitzt weiter innen, die Spur wird schmaler."));
  }
  if (bezug("reifen") === "drucken") {
    s.append(h("div", { class: "zwischentitel" }, "Reifen (TPU, gedruckt)"),
      zahlFeld("Außen-Ø", r.aussendurchmesser, `${v.rad_aussendurchmesser} (Vorgabe)`, (x) => (r.aussendurchmesser = x), "mm", "0.5"),
      h("div", { class: "feld" }, h("label", {}, "Profil"),
        h("div", { class: "segment" }, [["rillen", "Rillen"], ["slick", "Slick"]].map(([p, name]) =>
          h("button", { class: r.profil === p ? "aktiv" : "", onclick: () => { r.profil = p; geaendert(); } }, name)))));
    if (r.profil === "rillen") s.append(zahlFeld("Rillen", r.rillen, "3", (x) => (r.rillen = x ?? 3), "", "1"));
  }
  if (bezug("felgen") !== "drucken" && bezug("reifen") !== "drucken") {
    s.append(h("p", { class: "hilfe" }, "Felgen und Reifen werden gekauft – ihre Maße kommen aus der Bibliothek (Schritt 3)."));
  }
}

// ------------------------------------------------------------------ Schritt 5
function zeichneLenkung() {
  const s = leeren($("s-lenkung"));
  const l = z.konfig.lenkung;
  s.append(
    zahlFeld("Einschlag", l.einschlag, "30", (x) => (l.einschlag = x ?? 30), "° innen", "1"),
    zahlFeld("Ackermann", l.ackermann, "100", (x) => (l.ackermann = x ?? 100), "%", "5"),
    zahlFeld("Servoweg", l.servo_weg, "35", (x) => (l.servo_weg = x ?? 35), "° je Seite", "1"),
    h("p", { class: "hilfe" },
      "Ackermann 100 %: das kurveninnere Rad lenkt so viel stärker ein, dass beide Räder um denselben Punkt rollen. ",
      "Weniger Ackermann lenkt gieriger ein, Drifter fahren oft deutlich darunter."),
    h("div", { class: "zwischentitel" }, "Fahrwerk"),
    zahlFeld("Sturzänderung", z.konfig.fahrwerk.sturz_aenderung, "-1", (x) => (z.konfig.fahrwerk.sturz_aenderung = x ?? -1), "° beim Einfedern", "0.1"),
    h("p", { class: "hilfe" },
      "Negativ = das Rad stellt sich beim Einfedern oben nach innen – mehr Grip in der Kurve. ",
      "Das Programm legt danach das mittlere Loch der Sturzstange fest und dimensioniert die Spurstangen so, dass sich die Vorspur beim Federn kaum ändert."));
  const k = z.ergebnis?.ok ? z.ergebnis.kennwerte : null;
  if (k) {
    s.append(h("div", { class: "lenkwerte" },
      ["Lenkeinschlag innen / außen", "Ackermann (bei 20°)", "Wendekreis (Durchmesser)", "Servohebel",
        "Sturzänderung", "Bump-Steer", "Federweg ein / aus", "Dämpferübersetzung"].map((name) =>
        k[name] ? h("div", {}, h("small", {}, name), h("b", {}, k[name])) : null)));
  }
}

function zeichneSchritte() {
  $("projektname").value = z.konfig.name;
  zeichneGrund();
  zeichneBauweise();
  zeichneKaufteile();
  zeichneRaeder();
  zeichneLenkung();
}

// ------------------------------------------------------------------ Berechnen
let anfrageNr = 0;
async function berechnen() {
  const nr = ++anfrageNr;
  $("lade").classList.add("an");
  $("status").textContent = "Berechne …";
  let r;
  try {
    r = await api("/api/berechnen", z.konfig);
  } catch (e) {
    r = { ok: false, fehler: [APP ? `Berechnung fehlgeschlagen: ${e.message}`
      : `Server nicht erreichbar (${e.message}). Läuft das Fenster mit dem RC-Konfigurator noch?`] };
  }
  if (nr !== anfrageNr) return; // veraltet
  z.ergebnis = r;
  if (r.ok) {
    $("fehlerbanner").classList.remove("an");
    await ladeModell(r);
    $("status").textContent = `${r.kennwerte["Druckteile"]} · ${r.kennwerte["Gewicht geschätzt"]}`;
  } else {
    const fb = leeren($("fehlerbanner"));
    fb.append(h("b", {}, "So lässt sich das Fahrzeug nicht bauen:"), h("ul", {}, r.fehler.map((f) => h("li", {}, f))));
    fb.classList.add("an");
    $("status").textContent = "Konfiguration unvollständig";
    gruppe.traverse((o) => { if (o.material) { o.material.transparent = true; o.material.opacity = 0.25; } });
  }
  $("lade").classList.remove("an");
  zeichneKaufteile();
  zeichneLenkung();
  zeichneErgebnis();
}

// ------------------------------------------------------------------ Ergebnis-Reiter
function zeichneErgebnis() {
  const r = z.ergebnis;
  zeichneDruck(r);
  zeichneKauf(r);
  zeichneMontage(r);
  zeichnePruefung(r);
  zeichneKennwerte(r);
}

function zeichneDruck(r) {
  const el = leeren($("r-druck"));
  if (!r?.ok) { el.append(h("p", { class: "hilfe" }, "Sobald die Konfiguration vollständig ist, erscheinen hier die Druckteile.")); return; }
  const ausgewaehlt = r.druckteile.filter((d) => !z.abgewaehlt.has(d.id));
  const stueck = ausgewaehlt.reduce((a, d) => a + d.menge, 0);
  const gramm = ausgewaehlt.reduce((a, d) => a + d.menge * d.gewicht_g, 0);
  const farbe = (bg) => (z.ergebnis.vorschau.find((v) => v.baugruppe === bg)?.farbe) || "#999";

  const tabelle = h("table", {},
    h("thead", {}, h("tr", {}, h("th", {}, ""), h("th", {}, "Teil"), h("th", { class: "zahl" }, "Menge"),
      h("th", { class: "zahl" }, "Maße (mm)"), h("th", { class: "zahl" }, "Gewicht"), h("th", {}, "Druckbett"),
      h("th", {}, "Druckeinstellung"))),
    h("tbody", {}, r.druckteile.map((d) => h("tr", {
      class: `klickbar ${z.markiert === d.id ? "markiert" : ""}`,
      onclick: (e) => { if (e.target.tagName !== "INPUT") markieren(d.id); },
    },
      h("td", {}, h("input", {
        type: "checkbox", checked: !z.abgewaehlt.has(d.id),
        onchange: (e) => { if (e.target.checked) z.abgewaehlt.delete(d.id); else z.abgewaehlt.add(d.id); zeichneDruck(z.ergebnis); },
      })),
      h("td", {}, h("span", { class: "farbpunkt", style: `background:${farbe(d.baugruppe)}` }), d.name),
      h("td", { class: "zahl" }, `${d.menge}×`),
      h("td", { class: "zahl" }, d.masse.map((x) => Math.round(x)).join(" × ")),
      h("td", { class: "zahl" }, `${d.gewicht_g.toFixed(1)} g`),
      h("td", {}, d.bett_ok ? h("span", { class: "ok" }, "passt") : h("span", { class: "nok" }, "zu groß")),
      h("td", { class: "druckeinstellung", title: d.druck_hinweis || "" }, d.druck,
        d.druck_hinweis ? h("small", {}, d.druck_hinweis) : null)))));

  const formate = [["sammel", "Alle Teile in einer 3MF (Bambu Studio)", true], ["3mf", "3MF je Teil", true], ["step", "STEP je Teil (für Fusion 360)", false], ["stl", "STL je Teil", false]];
  z.formate ??= Object.fromEntries(formate.map(([k, , an]) => [k, an]));
  const ergebnisBox = h("div", { class: "ergebnis" });
  if (z.letzterExport) zeigeExport(ergebnisBox, z.letzterExport);

  const box = h("div", { class: "exportbox" },
    h("h3", {}, "Export"),
    APP ? null : h("div", { class: "feld" }, h("label", {}, "Ordner"),
      h("input", { type: "text", id: "zielordner", value: z.ziel || "", placeholder: `ausgabe/${z.konfig.name}`, oninput: (e) => (z.ziel = e.target.value) })),
    h("div", { class: "formate" }, formate.map(([k, name]) => h("label", {},
      h("input", { type: "checkbox", checked: z.formate[k], onchange: (e) => (z.formate[k] = e.target.checked) }), name))),
    h("button", { class: "gross", disabled: !ausgewaehlt.length, onclick: exportieren },
      `${ausgewaehlt.length} ${ausgewaehlt.length === 1 ? "Teil" : "Teile"} exportieren`),
    h("p", { class: "hilfe" }, "Dazu kommen immer Stückliste (Markdown und CSV für Excel), Montageanleitung und Projektdatei."),
    ergebnisBox);

  el.append(h("div", { class: "druck-raster" },
    h("div", {},
      h("div", { class: "tabellenkopf" },
        h("button", { class: "leise klein", onclick: () => { z.abgewaehlt.clear(); zeichneDruck(z.ergebnis); } }, "Alle"),
        h("button", { class: "leise klein", onclick: () => { r.druckteile.forEach((d) => z.abgewaehlt.add(d.id)); zeichneDruck(z.ergebnis); } }, "Keine"),
        h("span", { class: "summe" }, `Ausgewählt: ${stueck} Stück, ca. ${Math.round(gramm)} g Filament`)),
      tabelle),
    box));
}

function zeigeExport(box, e) {
  leeren(box);
  if (!e.ok) { box.append(h("span", { class: "nok" }, e.fehler.join("; "))); return; }
  if (APP) {
    box.append(h("div", { class: "ok" }, `✓ ${e.dateien.length} Dateien in ${e.zipname}`),
      h("div", { class: "knopfzeile" },
        h("button", { class: "klein", onclick: () => APP.speichern(e) }, "Herunterladen"),
        APP.kannTeilen(e) ? h("button", { class: "leise klein", onclick: () => APP.teilen(e) }, "Teilen …") : null));
    return;
  }
  box.append(h("div", { class: "ok" }, `✓ ${e.dateien.length} Dateien gespeichert in`), h("div", {}, e.ordner),
    h("button", { class: "leise klein", style: "margin-top:8px", onclick: () => api("/api/ordner", { pfad: e.ordner }) }, "Ordner öffnen"));
}

async function exportieren(ev) {
  const knopf = ev.target;
  knopf.disabled = true;
  const alt = knopf.textContent;
  knopf.textContent = "Exportiere …";
  const auswahl = z.ergebnis.druckteile.filter((d) => !z.abgewaehlt.has(d.id)).map((d) => d.id);
  const formate = Object.entries(z.formate).filter(([, an]) => an).map(([k]) => k);
  try {
    z.letzterExport = await api("/api/export", { konfig: z.konfig, auswahl, formate: formate.length ? formate : ["3mf"], ziel: z.ziel || "" });
  } catch (e) {
    z.letzterExport = { ok: false, fehler: [e.message] };
  }
  knopf.disabled = false;
  knopf.textContent = alt;
  zeichneDruck(z.ergebnis);
  if (z.letzterExport.ok) {
    toast("Export fertig");
    if (APP) APP.speichern(z.letzterExport);
  }
}

function zeichneKauf(r) {
  const el = leeren($("r-kauf"));
  if (!r?.ok) return;
  for (const gruppe of ["Kaufteil", "Normteil"]) {
    const zeilen = r.kaufliste.filter((p) => p.gruppe === gruppe);
    el.append(h("div", { class: "zwischentitel" }, gruppe === "Kaufteil" ? "Kaufteile" : "Normteile (Schrauben, Stifte, Gestänge)"),
      h("table", {},
        h("thead", {}, h("tr", {}, h("th", { class: "zahl" }, "Menge"), h("th", {}, "Bezeichnung"), h("th", {}, "Hinweis"))),
        h("tbody", {}, zeilen.map((p) => h("tr", {},
          h("td", { class: "zahl" }, `${p.menge}×`),
          h("td", {}, p.link ? h("a", { href: p.link, target: "_blank", rel: "noopener" }, p.bezeichnung) : p.bezeichnung,
            p.quelle ? h("span", { class: `abzeichen ${p.quelle}` }, p.quelle) : null),
          h("td", { class: p.hinweis && !p.hinweis.startsWith("geschätzt") ? "nok" : "hinweis" }, p.hinweis || ""))))));
  }
}

// ------------------------------------------------------------------ Montage
z.montageSchritt = null;
const gehoertZu = (id, eintrag) => id === eintrag || id.startsWith(eintrag + "-");
function schrittVon(id) {
  const schritte = z.ergebnis?.montage || [];
  for (let i = 0; i < schritte.length; i++) if (schritte[i].teile.some((e) => gehoertZu(id, e))) return i;
  return schritte.length; // nicht zugeordnet: erst am Ende
}

function zeichneMontage(r) {
  const el = leeren($("r-montage"));
  if (!r?.ok) return;
  const n = z.montageSchritt ?? 0;
  const schritt = r.montage[n];
  el.append(h("div", { class: "montage" },
    h("ol", { class: "montage-liste" }, r.montage.map((m, i) => h("li", {
      class: i === n ? "aktiv" : i < n ? "fertig" : "",
      onclick: () => { z.montageSchritt = i; zeichneMontage(r); montageAnwenden(); },
    }, m.titel))),
    h("div", { class: "montage-schritt" },
      h("div", { class: "montage-kopf" },
        h("button", { class: "leise klein", disabled: n === 0, onclick: () => { z.montageSchritt = n - 1; zeichneMontage(r); montageAnwenden(); } }, "← Zurück"),
        h("b", {}, `Schritt ${n + 1} von ${r.montage.length}: ${schritt.titel}`),
        h("button", { class: "klein", disabled: n === r.montage.length - 1, onclick: () => { z.montageSchritt = n + 1; zeichneMontage(r); montageAnwenden(); } }, "Weiter →")),
      h("ul", {}, schritt.text.map((t) => h("li", {}, t))),
      h("p", { class: "hilfe" }, "In der 3D-Ansicht sind die Teile dieses Schritts hervorgehoben, spätere sind ausgeblendet."))));
}

function montageAnwenden() {
  if (z.montageSchritt === null) { kaufModusAnwenden(); markieren(z.markiert, false); return; }
  for (const m of gruppe.children) {
    const i = schrittVon(m.userData.id);
    m.visible = i <= z.montageSchritt;
    const aktuell = i === z.montageSchritt;
    m.material.emissive?.setHex(aktuell ? 0x7a3500 : 0x000000);
    m.material.transparent = !aktuell;
    m.material.opacity = aktuell ? 1 : 0.35;
    m.material.depthWrite = aktuell;
    m.material.needsUpdate = true;
  }
}

function zeichnePruefung(r) {
  const el = leeren($("r-pruefung"));
  const zaehler = $("zaehler-pruefung");
  zaehler.className = "zaehler";
  if (!r) return;
  if (!r.ok) {
    zaehler.textContent = r.fehler.length;
    zaehler.classList.add("fehler");
    el.append(h("ul", { class: "liste-pruefung" }, r.fehler.map((f) => h("li", { class: "fehler" }, f))));
    return;
  }
  const kollision = r.hinweise.filter((x) => x.startsWith("Kollision"));
  zaehler.textContent = r.hinweise.length || "";
  if (kollision.length) zaehler.classList.add("fehler");
  const liste = h("ul", { class: "liste-pruefung" });
  if (!kollision.length) liste.append(h("li", { class: "gut" }, "Keine Kollisionen zwischen Kaufteilen und Druckteilen gefunden."));
  for (const x of r.hinweise) liste.append(h("li", { class: x.startsWith("Kollision") ? "fehler" : "" }, x));
  el.append(liste);
}

function zeichneKennwerte(r) {
  const el = leeren($("r-kennwerte"));
  if (!r?.ok) return;
  if (r.kinematik?.length) {
    const flaeche = h("canvas", { width: 640, height: 220, class: "diagramm" });
    el.append(h("div", { class: "zwischentitel" }, "Sturz und Vorspur über den Federweg (vorn links, hinten gleich)"), flaeche);
    diagramm(flaeche, r.kinematik);
  }
  el.append(h("div", { class: "kennwerte" }, Object.entries(r.kennwerte).map(([k, v]) => h("div", { class: "kennwert" }, h("small", {}, k), h("b", {}, v)))));
}

function diagramm(canvas, daten) {
  const c = canvas.getContext("2d");
  const B = canvas.width, H = canvas.height, rand = { l: 48, r: 16, o: 14, u: 30 };
  const xs = daten.map((d) => d[0]);
  const ys = daten.flatMap((d) => [d[1], d[2]]);
  const x0 = Math.min(...xs), x1 = Math.max(...xs);
  const ymax = Math.max(1, ...ys.map(Math.abs)) * 1.15;
  const px = (x) => rand.l + ((x - x0) / (x1 - x0 || 1)) * (B - rand.l - rand.r);
  const py = (y) => rand.o + ((ymax - y) / (2 * ymax)) * (H - rand.o - rand.u);
  c.clearRect(0, 0, B, H);
  c.font = "11px system-ui"; c.fillStyle = "#6a6f76"; c.strokeStyle = "#e3dfd8";
  for (const y of [-ymax, -ymax / 2, 0, ymax / 2, ymax]) {
    c.beginPath(); c.moveTo(rand.l, py(y)); c.lineTo(B - rand.r, py(y)); c.stroke();
    c.fillText(`${y.toFixed(1)}°`, 6, py(y) + 4);
  }
  c.fillText(`${x0.toFixed(1)} mm`, px(x0), H - 10);
  c.fillText(`+${x1.toFixed(1)} mm`, px(x1) - 46, H - 10);
  c.fillText("← ausfedern     einfedern →", px(0) - 70, H - 10);
  const linie = (i, farbe) => {
    c.strokeStyle = farbe; c.lineWidth = 2; c.beginPath();
    daten.forEach((d, k) => (k ? c.lineTo(px(d[0]), py(d[i])) : c.moveTo(px(d[0]), py(d[i]))));
    c.stroke();
  };
  linie(1, "#c45f1a"); linie(2, "#2e86c1");
  c.fillStyle = "#c45f1a"; c.fillText("Sturz", B - 110, 24);
  c.fillStyle = "#2e86c1"; c.fillText("Vorspur", B - 60, 24);
}

// ------------------------------------------------------------------ 3D-Ansicht
const ansicht = $("ansicht");
const renderer = new THREE.WebGLRenderer({ antialias: true, alpha: true });
renderer.setPixelRatio(Math.min(window.devicePixelRatio, 2));
ansicht.prepend(renderer.domElement);
const szene = new THREE.Scene();
const kamera = new THREE.PerspectiveCamera(35, 1, 1, 10000);
kamera.up.set(0, 0, 1);
const steuerung = new OrbitControls(kamera, renderer.domElement);
steuerung.enableDamping = true;
szene.add(new THREE.HemisphereLight(0xffffff, 0xb9b2a6, 1.6));
const sonne = new THREE.DirectionalLight(0xffffff, 1.6);
sonne.position.set(300, -400, 600);
szene.add(sonne);
const sonne2 = new THREE.DirectionalLight(0xffffff, 0.5);
sonne2.position.set(-300, 300, 200);
szene.add(sonne2);
const raster = new THREE.GridHelper(1000, 40, 0xcfc8bc, 0xdfd9cf);
raster.rotation.x = Math.PI / 2;
szene.add(raster);
const gruppe = new THREE.Group();
szene.add(gruppe);
let kaufModus = "an";
let ersteAnsicht = true;

function groesse() {
  const { clientWidth: b, clientHeight: hh } = ansicht;
  renderer.setSize(b, hh, false);
  kamera.aspect = b / Math.max(hh, 1);
  kamera.updateProjectionMatrix();
}
new ResizeObserver(groesse).observe(ansicht);
(function schleife() { requestAnimationFrame(schleife); steuerung.update(); renderer.render(szene, kamera); })();

function ansichtZuruecksetzen() {
  const box = new THREE.Box3().setFromObject(gruppe);
  if (box.isEmpty()) return;
  const mitte = box.getCenter(new THREE.Vector3());
  // im Hochformat weiter weg, damit das ganze Fahrzeug ins schmale Fenster passt
  const r = box.getSize(new THREE.Vector3()).length() * Math.max(1, 1.25 / Math.max(kamera.aspect || 1, 0.3));
  steuerung.target.copy(mitte);
  kamera.position.set(mitte.x - r * 0.85, mitte.y - r * 0.95, mitte.z + r * 0.65);
  raster.position.set(mitte.x, mitte.y, 0);
  steuerung.update();
}

async function ladeModell(r) {
  const puffer = APP ? await APP.bytes(r.schluessel) : await (await fetch(`/api/mesh/${r.schluessel}`)).arrayBuffer();
  for (const kind of [...gruppe.children]) { kind.geometry?.dispose(); kind.material?.dispose(); gruppe.remove(kind); }
  for (const v of r.vorschau) {
    const pos = new Float32Array(puffer, v.pos[0], v.pos[1] * 3);
    const idx = new Uint32Array(puffer, v.idx[0], v.idx[1] * 3);
    const geo = new THREE.BufferGeometry();
    geo.setAttribute("position", new THREE.BufferAttribute(pos, 3));
    geo.setIndex(new THREE.BufferAttribute(idx, 1));
    const mat = new THREE.MeshStandardMaterial({ color: v.farbe, roughness: v.art === "druck" ? 0.65 : 0.45, metalness: v.art === "druck" ? 0.0 : 0.25, flatShading: true });
    const mesh = new THREE.Mesh(geo, mat);
    mesh.userData = v;
    gruppe.add(mesh);
  }
  kaufModusAnwenden();
  markieren(z.markiert, false);
  if (z.montageSchritt !== null) montageAnwenden();
  if (ersteAnsicht) { ansichtZuruecksetzen(); ersteAnsicht = false; }
}

function kaufModusAnwenden() {
  for (const m of gruppe.children) {
    const kauf = m.userData.art === "kauf";
    m.visible = !(kauf && kaufModus === "aus");
    m.material.transparent = kauf && kaufModus === "glas";
    m.material.opacity = kauf && kaufModus === "glas" ? 0.25 : 1;
    m.material.depthWrite = !(kauf && kaufModus === "glas");
    m.material.needsUpdate = true;
  }
}

function markieren(id, umschalten = true) {
  z.markiert = umschalten && z.markiert === id ? null : id;
  kaufModusAnwenden();
  for (const m of gruppe.children) {
    const treffer = z.markiert && m.userData.art === "druck" && m.userData.id.startsWith(z.markiert + "-") &&
      /^\d+$/.test(m.userData.id.slice(z.markiert.length + 1));
    m.material.emissive?.setHex(treffer ? 0x7a3500 : 0x000000);
    if (z.markiert && !treffer) {
      // alles andere zurücknehmen, damit das gewählte Teil gut zu sehen ist
      m.material.transparent = true;
      m.material.opacity = Math.min(m.material.opacity, 0.15);
      m.material.depthWrite = false;
      m.material.needsUpdate = true;
    }
  }
  const info = $("ansicht-info");
  const teil = z.ergebnis?.druckteile?.find((d) => d.id === z.markiert);
  info.style.display = teil ? "block" : "none";
  info.textContent = teil ? `${teil.name} · ${teil.menge}× · ${teil.masse.map(Math.round).join(" × ")} mm` : "";
  if (umschalten && z.ergebnis?.ok) zeichneDruck(z.ergebnis);
}

// Klick in der Ansicht: Teil finden
const strahl = new THREE.Raycaster();
let mausStart = null;
renderer.domElement.addEventListener("pointerdown", (e) => (mausStart = [e.clientX, e.clientY]));
renderer.domElement.addEventListener("pointerup", (e) => {
  if (!mausStart || Math.hypot(e.clientX - mausStart[0], e.clientY - mausStart[1]) > 4) return;
  const rect = renderer.domElement.getBoundingClientRect();
  strahl.setFromCamera(new THREE.Vector2(((e.clientX - rect.left) / rect.width) * 2 - 1, -((e.clientY - rect.top) / rect.height) * 2 + 1), kamera);
  const treffer = strahl.intersectObjects(gruppe.children.filter((m) => m.visible)).find((t) => t.object.material.opacity > 0.5);
  if (!treffer) { markieren(null); return; }
  const v = treffer.object.userData;
  if (v.art === "druck") {
    const id = v.id.replace(/-\d+$/, "");
    markieren(id);
    zeigeReiter("druck");
  } else {
    markieren(null);
    const info = $("ansicht-info");
    info.style.display = "block";
    info.textContent = `Kaufteil: ${v.name}`;
  }
});

// ------------------------------------------------------------------ Reiter, Kopf
function zeigeReiter(name) {
  for (const b of $("reiter").children) b.classList.toggle("aktiv", b.dataset.reiter === name);
  for (const r of ["druck", "kauf", "montage", "pruefung", "kennwerte"]) $(`r-${r}`).hidden = r !== name;
  if (name !== "montage" && z.montageSchritt !== null) { z.montageSchritt = null; montageAnwenden(); }
  if (name === "montage" && z.montageSchritt === null && z.ergebnis?.ok) { z.montageSchritt = 0; zeichneMontage(z.ergebnis); montageAnwenden(); }
}
$("reiter").addEventListener("click", (e) => { const b = e.target.closest("button"); if (b) zeigeReiter(b.dataset.reiter); });
$("kaufteil-modus").addEventListener("click", (e) => {
  const b = e.target.closest("button");
  if (!b) return;
  kaufModus = b.dataset.modus;
  for (const x of $("kaufteil-modus").children) x.classList.toggle("aktiv", x === b);
  kaufModusAnwenden();
});
$("btn-ansicht").addEventListener("click", ansichtZuruecksetzen);

$("projektname").addEventListener("change", (e) => {
  const sauber = e.target.value.trim().replace(/\s+/g, "-").replace(/[^A-Za-z0-9_-]/g, "") || "mein-rc-auto";
  e.target.value = sauber;
  z.konfig.name = sauber;
  geaendert({ neuZeichnen: false });
});
$("btn-neu").addEventListener("click", () => {
  const name = z.konfig.name;
  z.konfig = STANDARD();
  z.konfig.name = name;
  z.abgewaehlt.clear();
  toast("Auf die Vorgaben zurückgesetzt");
  geaendert();
});
$("btn-speichern").addEventListener("click", async () => {
  const r = await api("/api/projekt", z.konfig);
  if (r.ok) { toast(`Gespeichert: ${r.datei}`); fuelleProjektliste(r.projekte); }
  else toast("Speichern fehlgeschlagen");
});
$("projektliste").addEventListener("change", async (e) => {
  const name = e.target.value;
  e.target.value = "";
  if (!name) return;
  const geladen = await api(`/api/projekt?name=${encodeURIComponent(name)}`);
  z.konfig = zusammenfuehren(STANDARD(), geladen);
  z.abgewaehlt.clear();
  z.letzterExport = null;
  ersteAnsicht = true;
  toast(`Projekt „${name}“ geöffnet`);
  geaendert();
});
function fuelleProjektliste(liste) {
  const sel = leeren($("projektliste"));
  sel.append(h("option", { value: "" }, liste.length ? "Öffnen …" : "Keine Projekte"));
  for (const p of liste) sel.append(h("option", { value: p }, p));
}
function zusammenfuehren(basis, neu) {
  for (const [k, v] of Object.entries(neu || {})) {
    if (v && typeof v === "object" && !Array.isArray(v) && basis[k] && typeof basis[k] === "object") basis[k] = zusammenfuehren({ ...basis[k] }, v);
    else basis[k] = v;
  }
  return basis;
}

// ------------------------------------------------------------------ Start
document.body.dataset.mobil = "einstellen";
for (const b of document.querySelectorAll("#mobilwahl button")) {
  b.addEventListener("click", () => {
    document.body.dataset.mobil = b.dataset.mobil;
    for (const x of document.querySelectorAll("#mobilwahl button")) x.classList.toggle("aktiv", x === b);
    if (b.dataset.mobil === "ansehen") {
      requestAnimationFrame(() => {
        groesse();
        if (!z.mobilGesehen) { z.mobilGesehen = true; $("btn-ansicht").click(); } // Kamera auf das jetzt sichtbare Fenster einpassen
      });
    }
  });
}
(async function start() {
  z.stamm = await api("/api/stammdaten");
  if (z.stamm.bibliothek_fehler.length) {
    toast(`Bibliothek hat ${z.stamm.bibliothek_fehler.length} fehlerhafte Einträge – siehe Konsole`);
    console.warn(z.stamm.bibliothek_fehler);
  }
  const lokal = ladenLokal();
  if (lokal) z.konfig = zusammenfuehren(STANDARD(), lokal);
  if (!z.stamm.massstaebe.some((m) => m.massstab === z.konfig.massstab)) z.konfig.massstab = z.stamm.massstaebe[0].massstab;
  if (!z.stamm.profile.some((p) => p.id === z.konfig.druckprofil)) z.konfig.druckprofil = z.stamm.profile[0]?.id;
  fuelleProjektliste(z.stamm.projekte);
  zeichneSchritte();
  groesse();
  berechnen();
})();
