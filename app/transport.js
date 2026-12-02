// Handy-App: verbindet die Oberfläche (static/app.js) mit dem Rechen-Worker statt mit einem Server.
(function () {
  const worker = new Worker("rechner.js", { type: "module" });
  let naechste = 1;
  const offen = new Map();

  // Startbildschirm, solange Python und der CAD-Kern laden
  const decke = document.createElement("div");
  decke.id = "startdecke";
  decke.innerHTML = `
    <div class="startkarte">
      <svg viewBox="0 0 32 32" aria-hidden="true"><rect x="3" y="12" width="26" height="8" rx="2"/><circle cx="9" cy="22" r="5"/><circle cx="23" cy="22" r="5"/></svg>
      <h1>RC-Konfigurator</h1>
      <p id="start-text">Wird gestartet …</p>
      <div class="startbalken"><div id="start-balken"></div></div>
      <p class="start-hinweis">Beim ersten Start lädt die App ihre Rechenteile (ca. 75 MB, einmalig).
        Danach läuft sie ohne Internet. Der Start dauert auf dem Handy etwa eine Minute.</p>
    </div>`;
  const zeigen = () => document.body.prepend(decke);
  if (document.body) zeigen(); else document.addEventListener("DOMContentLoaded", zeigen);

  worker.onmessage = (ev) => {
    const m = ev.data;
    if (m.art === "fortschritt") {
      const t = document.getElementById("start-text");
      const b = document.getElementById("start-balken");
      if (t) t.textContent = m.text;
      if (b) b.style.width = `${Math.round(m.anteil * 100)}%`;
      if (m.anteil >= 1) setTimeout(() => decke.remove(), 300);
      return;
    }
    const p = offen.get(m.id);
    if (!p) return;
    offen.delete(m.id);
    if (m.art === "fehler") p.nein(new Error(m.text));
    else p.ja(m.ergebnis);
  };
  worker.onerror = (e) => {
    const t = document.getElementById("start-text");
    if (t) t.textContent = `Start fehlgeschlagen: ${e.message || e}`;
  };

  function frage(nachricht, transfer) {
    const id = naechste++;
    return new Promise((ja, nein) => {
      offen.set(id, { ja, nein });
      worker.postMessage({ id, ...nachricht }, transfer || []);
    });
  }
  frage({ art: "start" }); // sofort mit dem Laden beginnen

  function datei(e) {
    return new File([e.zip], e.zipname, { type: "application/zip" });
  }

  window.RC_TRANSPORT = {
    app: true,
    api: (pfad, daten) => frage({ art: "api", pfad, daten }),
    bytes: (schluessel) => frage({ art: "bytes", schluessel }),
    speichern(e) {
      const url = URL.createObjectURL(new Blob([e.zip], { type: "application/zip" }));
      const a = document.createElement("a");
      a.href = url;
      a.download = e.zipname;
      document.body.append(a);
      a.click();
      a.remove();
      setTimeout(() => URL.revokeObjectURL(url), 60000);
    },
    kannTeilen(e) {
      try { return !!(navigator.canShare && navigator.canShare({ files: [datei(e)] })); } catch { return false; }
    },
    async teilen(e) {
      try { await navigator.share({ files: [datei(e)], title: e.zipname }); } catch { /* abgebrochen */ }
    },
  };

  if ("serviceWorker" in navigator) {
    window.addEventListener("load", () => navigator.serviceWorker.register("sw.js").catch(() => {}));
  }
})();
