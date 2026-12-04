// Menu d'accueil (école, couleur), partagé par le jeu (game.js) et la page leurre (lobby.js).
const $ = (id) => document.getElementById(id);

export const COLORS = ["#c8553d", "#e0a526", "#5e9e3a", "#2f8f83", "#3d7cc8", "#6a4fc8", "#c84f9e", "#f2efe8", "#2a2d33", "#8a5a33"];
export function loadChoice(choice) {
  try { Object.assign(choice, JSON.parse(localStorage.getItem("gavarnie-perso") || "{}")); } catch { /* stockage indisponible */ }
}

function pickButton(container, el, onPick) {
  el.type = "button";
  el.addEventListener("click", () => {
    for (const b of container.children) b.classList.remove("on");
    el.classList.add("on"); onPick();
  });
  container.append(el);
  return el;
}

export async function initMenu(choice) {
  let setColor = null;
  const box = $("schools");
  const none = document.createElement("button");
  none.textContent = "Aucune"; none.className = "none";
  pickButton(box, none, () => (choice.school = ""));
  let schools = [];
  try { schools = await (await fetch("/static/schools/schools.json")).json(); } catch { /* pas d'écoles */ }
  for (const sc of schools) {
    const b = document.createElement("button");
    const img = document.createElement("img");
    img.src = `/static/schools/${sc.slug}.png`; img.alt = sc.name;
    b.title = sc.name; b.append(img);
    b.style.borderBottom = `3px solid ${sc.color}`;
    // Choisir une école habille le grimpeur à ses couleurs (modifiable ensuite).
    pickButton(box, b, () => { choice.school = sc.slug; setColor?.(sc.color); });
    if (choice.school === sc.slug) b.classList.add("on");
  }
  if (!choice.school || !schools.some((sc) => sc.slug === choice.school)) { choice.school = ""; none.classList.add("on"); }

  const cbox = $("colors");
  for (const c of COLORS) {
    const b = document.createElement("button");
    b.style.background = c; b.title = c;
    pickButton(cbox, b, () => (choice.color = c));
    if (choice.color === c) b.classList.add("on");
  }
  // Couleur libre : un cercle arc-en-ciel ; une fois choisie, elle s'affiche au centre.
  const custom = document.createElement("input");
  custom.type = "color"; custom.value = choice.color; custom.title = "Autre couleur";
  const rainbow = "conic-gradient(#ff4d4d, #ffd84d, #6dff4d, #4dffe1, #4d6bff, #d64dff, #ff4d4d)";
  const showCustom = (c) => (custom.style.background = c ? `radial-gradient(circle, ${c} 0 42%, transparent 44%), ${rainbow}` : rainbow);
  custom.addEventListener("input", () => {
    choice.color = custom.value;
    for (const b of cbox.children) b.classList.remove("on");
    custom.classList.add("on"); showCustom(custom.value);
  });
  cbox.append(custom);
  if (!COLORS.includes(choice.color)) { custom.classList.add("on"); showCustom(choice.color); }
  setColor = (c) => {
    choice.color = c; custom.value = c;
    for (const b of cbox.children) b.classList.remove("on");
    const sw = [...cbox.querySelectorAll("button")].find((b) => b.title === c);
    if (sw) { sw.classList.add("on"); showCustom(null); } else { custom.classList.add("on"); showCustom(c); }
  };
  for (const b of cbox.querySelectorAll("button")) b.addEventListener("click", () => showCustom(null));
}
