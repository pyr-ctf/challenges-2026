(() => {
  const $ = (id) => document.getElementById(id);
  const form = $("form"), file = $("file"), drop = $("drop"), go = $("go");
  const screen = $("screen"), preview = $("preview"), hud = $("hud"), status = $("status");
  const airlock = document.querySelector(".airlock");

  const setStatus = (text, cls) => { status.textContent = text; status.className = "status " + (cls || ""); };
  const esc = (s) => String(s).replace(/[&<>"]/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]));

  function showFile(f) {
    if (!f) return;
    $("dropText").textContent = f.name;
    preview.src = URL.createObjectURL(f);
    preview.hidden = false;
    $("placeholder").hidden = true;
    hud.innerHTML = "";
    screen.className = "screen";
    airlock.classList.remove("open");
  }

  fetch("/api/info").then((r) => r.json()).then((i) => {
    if (i.credit) {
      const c = $("credit"), a = document.createElement("a");
      a.href = i.credit.page; a.target = "_blank"; a.rel = "noopener";
      a.textContent = "Wikimedia Commons";
      c.append(`Photo : ${i.credit.author || "auteur inconnu"}, ${i.credit.license}, `, a);
    }
  }).catch(() => {});

  // The bar's pilotaris open fire (pelotas from the counter, across the doorway).
  function volley(n) {
    const v = $("volley"), w = v.clientWidth, h = v.clientHeight;
    for (let k = 0; k < n; k++) {
      setTimeout(() => {
        const b = document.createElement("span");
        b.className = "pelota";
        const fromLeft = Math.random() < .5, y = h * (.15 + Math.random() * .6);
        b.style.setProperty("--x0", (fromLeft ? -30 : w + 10) + "px");
        b.style.setProperty("--y0", (y + (Math.random() - .5) * 120) + "px");
        b.style.setProperty("--x1", (w / 2 + (Math.random() - .5) * 140) + "px");
        b.style.setProperty("--y1", (h * .4 + (Math.random() - .5) * 120) + "px");
        v.append(b);
        setTimeout(() => {
          b.remove();
          const p = document.createElement("span");
          p.className = "plok";
          p.textContent = ["PLOK !", "TOK !", "PAF !"][k % 3];
          p.style.left = (w / 2 - 40 + (Math.random() - .5) * 120) + "px";
          p.style.top = (h * .35 + (Math.random() - .5) * 100) + "px";
          v.append(p);
          setTimeout(() => p.remove(), 700);
          const m = $("monitor");
          m.classList.remove("shake"); void m.offsetWidth; m.classList.add("shake");
        }, 450);
      }, k * 220);
    }
  }

  file.addEventListener("change", () => showFile(file.files[0]));
  ["dragenter", "dragover"].forEach((e) => drop.addEventListener(e, (ev) => { ev.preventDefault(); drop.classList.add("over"); }));
  ["dragleave", "drop"].forEach((e) => drop.addEventListener(e, (ev) => { ev.preventDefault(); drop.classList.remove("over"); }));
  drop.addEventListener("drop", (ev) => {
    if (ev.dataTransfer.files.length) { file.files = ev.dataTransfer.files; showFile(file.files[0]); }
  });

  function readout(r) {
    $("readout").hidden = false;
    $("linfTxt").textContent = `${r.l_inf}/255 (max ${r.l_inf_max})`;
    const lb = $("linfBar");
    lb.style.width = Math.min(100, (r.l_inf / r.l_inf_max) * 100) + "%";
    lb.className = r.l_inf > r.l_inf_max ? "bad" : "";
    const tb = $("tgtBar");
    if (r.target_confidence === undefined) {
      $("tgtTxt").textContent = "non analysé";
      tb.style.width = "0";
      $("top3").innerHTML = "";
      return;
    }
    $("tgtTxt").textContent = `${r.target_confidence.toFixed(2)} % (seuil ${r.min_confidence} %)`;
    tb.style.width = Math.min(100, r.target_confidence) + "%";
    tb.className = r.target_confidence >= r.min_confidence ? "" : "bad";
    $("top3").innerHTML = r.top.map((t) => `<li>${esc(t.label)} · ${t.confidence.toFixed(2)} %</li>`).join("");
  }

  form.addEventListener("submit", async (ev) => {
    ev.preventDefault();
    if (!file.files[0]) return;
    go.disabled = true;
    airlock.classList.remove("open");
    screen.className = "screen scanning";
    hud.innerHTML = "<span>IDENTIFICATION…</span>";
    setStatus("ARTZAIN vous dévisage…");
    const body = new FormData();
    body.append("file", file.files[0]);
    try {
      const [res] = await Promise.all([
        fetch("/api/scan", { method: "POST", body }),
        new Promise((ok) => setTimeout(ok, 1200)),
      ]);
      const r = await res.json();
      screen.className = "screen";
      if (!res.ok) {
        hud.innerHTML = "<span>ERREUR</span>";
        setStatus(r.detail || "Erreur caméra.", "ko");
        return;
      }
      readout(r);
      if (r.status === "rejected") {
        screen.className = "screen alarm";
        hud.innerHTML = "<span>⚠ FAUX</span>";
        setStatus(r.message, "alarm");
        volley(6);
      } else if (r.status === "success") {
        hud.innerHTML = `<span>${esc(r.top[0].label)} ${r.top[0].confidence.toFixed(1)} %</span>`;
        setStatus(r.message, "ok");
        $("flag").textContent = r.flag;
        setTimeout(() => airlock.classList.add("open"), 500);
      } else {
        screen.className = "screen warn";
        hud.innerHTML = `<span>${esc(r.top[0].label)} ${r.top[0].confidence.toFixed(1)} %</span>`;
        setStatus(r.message, "ko");
        volley(3);
      }
    } catch (e) {
      screen.className = "screen";
      setStatus("Caméra injoignable.", "ko");
    } finally {
      go.disabled = false;
    }
  });
})();
