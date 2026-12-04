(() => {
  const log = document.getElementById("log");
  const form = document.getElementById("form");
  const input = document.getElementById("input");
  const send = document.getElementById("send");
  const history = [];

  function bubble(role, text) {
    const row = document.createElement("div");
    row.className = "msg " + role;
    const b = document.createElement("div");
    b.className = "bubble";
    b.textContent = text;
    row.appendChild(b);
    log.appendChild(row);
    log.scrollTop = log.scrollHeight;
    return b;
  }

  function typing() {
    const b = bubble("bot", "");
    b.classList.add("typing");
    b.innerHTML = "<span></span><span></span><span></span>";
    return b;
  }

  const sleep = (ms) => new Promise((r) => setTimeout(r, ms));

  async function reveal(el, text) {
    el.classList.remove("typing");
    el.textContent = "";
    // Word by word, like a streamed LLM answer; long tokens (base64) in chunks.
    const parts = text.match(/\S{1,24}|\s+/g) || [];
    for (const p of parts) {
      el.textContent += p;
      log.scrollTop = log.scrollHeight;
      if (p.trim()) await sleep(25 + Math.random() * 35);
    }
  }

  async function submit() {
    const message = input.value.trim();
    if (!message) return;
    input.value = "";
    input.style.height = "";
    send.disabled = true;
    bubble("user", message);
    const t = typing();
    try {
      await sleep(400 + Math.random() * 600);
      const r = await fetch("api/chat", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ message, history }),
      });
      const data = await r.json();
      const reply = r.ok ? data.reply : "Désolée, je n'ai pas pu traiter ce message.";
      await reveal(t, reply);
      if (r.ok) {
        history.push({ role: "user", content: message }, { role: "assistant", content: reply });
        history.splice(0, Math.max(0, history.length - 20));
      }
    } catch (e) {
      await reveal(t, "Connexion perdue avec Marmotte. Réessayez dans un instant.");
    } finally {
      send.disabled = false;
      input.focus();
    }
  }

  form.addEventListener("submit", (e) => {
    e.preventDefault();
    submit();
  });
  input.addEventListener("keydown", (e) => {
    if (e.key === "Enter" && !e.shiftKey) {
      e.preventDefault();
      submit();
    }
  });
  input.addEventListener("input", () => {
    input.style.height = "";
    input.style.height = Math.min(input.scrollHeight, 160) + "px";
  });
  input.focus();
})();
