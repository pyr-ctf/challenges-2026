// Gavarnie : client. La physique tourne ici, en 2D (x, y en pixels de la carte), et le
// serveur vérifie chaque position. Le rendu est en 3D (world.js, fauna.js), mais le jeu
// reste dans un plan : gauche / droite / saut.
import { THREE, roughen, mat, textSprite, setLabel, clamp } from "./util.js";
import { createWorld } from "./world.js";
import { createFauna } from "./fauna.js";
import { initMenu, loadChoice } from "./menu.js";
import { createCave } from "./cave.js";

const DT = 1 / 120, SEND_EVERY = 1 / 20;
const code = new URLSearchParams(location.search).get("code") || "";

// Stats du joueur, annoncées au serveur au join.
const PLAYER_STATS = { speed: 220, jump: 520, gravity: 1400 };

const ICE_ACC = 420;          // px/s² : sur le verglas, on ne s'arrête (ni ne démarre) pas net
const CRUMBLE_AFTER = 0.55;   // s debout sur une pierre instable avant qu'elle ne cède
const CRUMBLE_DOWN = 4;       // s avant qu'elle ne réapparaisse

const $ = (id) => document.getElementById(id);

let map, ws, me = null, stats = null, PW, PH;
const others = new Map();     // id -> {pseudo, x, y, tx, ty, won, mesh, label}
const roster = new Map();     // id -> {pseudo, color, school} (envoyé une fois, pas à chaque snap)
const choice = { school: "", color: "#c8553d" };
let simTime = 0;              // horloge du serveur, avancée pas à pas (corniches mouvantes)
const keys = new Set();
let acc = 0, sendAcc = 0, last = 0, toastTimer = 0, landing = null, clockOffset = 0;
let renderer, world, fauna, meMesh, meLabel;
const camPos = new THREE.Vector3(), camLook = new THREE.Vector3();
let events = [], rocks = [], knockVX = 0, hitCooldown = 0, zone = -1, lastAlti = 0, currentWind = 0;
let crumbleDown, crumbleT;
const visited = new Set();
// La grotte de Casteret : l'intérieur n'arrive qu'au welcome des grimpeurs venus pour elle.
let cave = null, caveInfo = null, SW = 10, SH = 14, smallUntil = 0, munching = null, eatPending = false;
let caveK = 0, chamberSeen = false;
const bw = () => (me.small ? SW : PW), bh = () => (me.small ? SH : PH);
const feetY = () => me.y + bh();
const floorY = () => map.platforms[0].y;
const isUnder = () => !!me && feetY() > floorY() + 0.5;

// Même règle que map.py (point_open / box_open) : l'espace ouvert = le ciel au-dessus du sol,
// plus les vides de la grotte (bornes incluses).
function pointOpen(px, py) {
  if (px >= 0 && px <= map.width && py >= -2000 && py <= floorY()) return true;
  for (const r of caveInfo?.rects || []) if (r[0] <= px && px <= r[2] && r[1] <= py && py <= r[3]) return true;
  return false;
}
function boxOpen(x, y, w, h) {
  const nx = Math.max(1, Math.ceil(w / 4)), ny = Math.max(1, Math.ceil(h / 4));
  for (let i = 0; i <= nx; i++) { const fx = x + w * i / nx; if (!pointOpen(fx, y) || !pointOpen(fx, y + h)) return false; }
  for (let j = 1; j < ny; j++) { const fy = y + h * j / ny; if (!pointOpen(x, fy) || !pointOpen(x + w, fy)) return false; }
  return true;
}

const serverNow = () => (Date.now() + clockOffset) / 1000;
const localNow = () => performance.now() / 1000;

function toast(text, ms = 3500) {
  const t = $("toast");
  t.textContent = text; t.classList.add("show");
  clearTimeout(toastTimer); toastTimer = setTimeout(() => t.classList.remove("show"), ms);
}

addEventListener("keydown", (e) => {
  if (document.activeElement === $("pseudo")) return;
  if (e.key.toLowerCase() === "e" && !e.repeat) act();
  if (e.key.toLowerCase() === "r" && !e.repeat) openRegister();
  keys.add(e.key.toLowerCase());
  if ([" ", "arrowup", "arrowleft", "arrowright"].includes(e.key.toLowerCase())) e.preventDefault();
});
addEventListener("keyup", (e) => keys.delete(e.key.toLowerCase()));
addEventListener("blur", () => keys.clear());

loadChoice(choice);
initMenu(choice);

// Dès l'arrivée sur la page : le cirque en fond (caméra de survol) et une connexion en
// spectateur (« watch ») qui montre les vrais grimpeurs. Le join part sur la même connexion.
let pendingJoin = false;

function connect() {
  ws = new WebSocket(`${location.protocol === "https:" ? "wss" : "ws"}://${location.host}/ws`);
  ws.onopen = () => ws.send(JSON.stringify({ type: "watch", code }));
  ws.onmessage = (ev) => onMessage(JSON.parse(ev.data));
  ws.onclose = () => {
    if (me) toast("Connexion perdue. Recharge la page.", 1e9);
    else setTimeout(connect, 2000);
  };
}

function sendJoin() {
  ws.send(JSON.stringify({
    type: "join", pseudo: $("pseudo").value, code, stats: PLAYER_STATS,
    school: choice.school, color: choice.color,
    debug: new URLSearchParams(location.search).get("debug") || undefined,
  }));
}

$("join-form").addEventListener("submit", (e) => {
  e.preventDefault();
  if (me) return;                                     // déjà en jeu (Espace sur le bouton)
  $("join-error").textContent = "";
  try { localStorage.setItem("gavarnie-perso", JSON.stringify(choice)); } catch { /* stockage indisponible */ }
  if (ws && ws.readyState === WebSocket.OPEN && watching) sendJoin();
  else pendingJoin = true;                            // envoyé dès que la connexion est prête
});

let watching = false;
(async function boot() {
  map = await (await fetch(`/map.json?code=${encodeURIComponent(code)}`)).json();
  ({ w: PW, h: PH } = map.player);
  if (map.cave_mouth) ({ w: SW, h: SH } = map.cave_mouth.small);
  crumbleDown = new Float64Array(map.platforms.length);
  crumbleT = new Float64Array(map.platforms.length);
  try { initWorld(); } catch (err) {
    console.error(err);
    $("join-error").textContent = "WebGL indisponible dans ce navigateur : le jeu ne pourra pas s'afficher.";
  }
  connect();
  requestAnimationFrame(frame);
})();

function onMessage(m) {
  switch (m.type) {
    case "error":
      if (!me) $("join-error").textContent = m.msg;
      break;
    case "watching":
      watching = true;
      clockOffset = m.now * 1000 - Date.now();
      for (const [id, pseudo, color, school, jet] of m.roster || []) roster.set(id, { pseudo, color, school, jet: !!jet });
      if (m.seed !== map.seed) fetch(`/map.json?code=${encodeURIComponent(code)}`).then((r) => r.json()).then((mm) => onMessage({ type: "newmap", map: mm, quiet: true }));
      for (const ev of m.events || []) applyEvent(ev, true);
      if (pendingJoin) { pendingJoin = false; sendJoin(); }
      break;
    case "board":
      renderBoard(m.top); break;
    case "signing":
      signing = { start: localNow(), dur: m.duration, sent: false }; break;
    case "sign_cancel":
    case "sign_refused":
      signing = null;
      if (m.reason) toast(m.reason);
      break;
    case "welcome":
      if (!world) { $("join-error").textContent = "WebGL indisponible dans ce navigateur."; break; }
      stats = m.stats;
      clockOffset = m.now * 1000 - Date.now();
      for (const [id, pseudo, color, school, jet] of m.roster || []) roster.set(id, { pseudo, color, school, jet: !!jet });
      me = { id: m.id, x: m.x, y: m.y, vx: 0, vy: 0, grounded: true, on: 0, jetpack: !!m.jetpack };
      others.get(m.id) && (removeOther(others.get(m.id)), others.delete(m.id));
      $("join").hidden = true; $("hud").hidden = false;
      document.activeElement?.blur();
      initPlayer();
      cairn = { x: m.cairn_x, reach: m.cairn_reach };
      caveInfo = m.cave || null;
      if (caveInfo && cave) cave.setInterior(caveInfo);
      renderBoard(m.board || []);
      if (me.jetpack) toast("Jetpack activé. Saute, puis garde Espace enfoncé pour voler.", 6000);
      break;
    case "correction":
      me.x = m.x; me.y = m.y; me.vy = 0;
      toast("Le cirque te rappelle à l'ordre : " + m.reason); break;
    case "snap": {
      if (!world) break;
      const seen = new Set();
      for (const [id, x, y, wonN, smallN] of m.players) {
        if (me && id === me.id) continue;
        const r = roster.get(id), won = !!wonN;
        if (!r) continue;
        const o0 = others.get(id);
        if (o0 && o0.small !== !!smallN) { o0.small = !!smallN; o0.mesh.scale.setScalar(o0.small ? 0.5 : 1); }
        if (!r) continue;
        seen.add(id);
        const o = others.get(id);
        if (o) {
          o.buf.push([m.t, x, y]);
          if (o.buf.length > 12) o.buf.shift();
          o.tx = x; o.ty = y;
          if (won !== o.won) { o.won = won; setLabel(o.label, r.pseudo, won); }
        } else {
          const n = makeOther(id, r, x, y, won);
          n.small = !!smallN; n.mesh.scale.setScalar(n.small ? 0.5 : 1);
          n.buf.push([m.t, x, y]);
          others.set(id, n);
        }
      }
      for (const [id, o] of others) if (!seen.has(id)) { removeOther(o); others.delete(id); }
      $("online").textContent = `${m.players.length} dans le cirque`;
      $("live").textContent = m.players.length ? `${m.players.length} grimpeur${m.players.length > 1 ? "s" : ""} dans le cirque en ce moment` : "";
      break;
    }
    case "roster_add": {
      const [id, pseudo, color, school, jet] = m.p;
      roster.set(id, { pseudo, color, school, jet: !!jet }); break;
    }
    case "roster_del":
      roster.delete(m.id); break;
    case "newmap":
      // Une équipe est sortie : le cirque se remodèle. On garde son altitude et on tombe
      // sur la corniche la plus proche du nouveau parcours.
      map = m.map;
      if (!world) break;
      world.buildPlatforms(map);
      crumbleDown = new Float64Array(map.platforms.length);
      crumbleT = new Float64Array(map.platforms.length);
      if (me) { me.on = -1; me.grounded = false; me.vy = Math.max(me.vy, 0); }
      fauna.reset(); visited.clear();
      if (!m.quiet) toast("Un éboulement remodèle tout le cirque ! Le parcours a changé.", 6000);
      break;
    case "event":
      if (world) applyEvent(m, false); break;
    case "summit":
      toast(`${m.pseudo} a atteint la brèche de Roland !`); break;
    case "win":
      signing = null; me.won = true;
      if (m.admin) { toast("La brèche, en jetpack. Pas de flag pour les tricheurs !", 6000); break; }
      if (m.redirect) { toast("Sans code d'équipe valide, pas de flag…"); setTimeout(() => location.href = m.redirect, 1500); }
      else { myFlag = m.flag; showRegister(m.flag, m.register || [], "summit"); $("reg-btn").hidden = false; }
      break;
    case "register":
      if (myFlag) showRegister(myFlag, m.entries || [], "summit");
      break;
    case "munching":
      munching = { start: localNow(), dur: m.duration }; break;
    case "eat_refused":
      munching = null; eatPending = false; toast(m.reason); break;
    case "small":
      munching = null; eatPending = false;
      if (!me.small) {   // rétréci au bord du puits : on glisse dedans (même règle que server.py)
        me.x = m.x; me.y = m.y; me.vx = me.vy = 0; me.grounded = false; me.small = true; setSize();
        toast("Le lichen a un drôle de goût… tu rapetisses et tu glisses dans le puits !", 5000);
      }
      smallUntil = m.until; break;
    case "grow":
      if (me.small) { me.small = false; me.x = m.x; me.y = m.y; smallUntil = 0; setSize(); }
      toast("Tu reprends ta taille."); break;
    case "expelled":
    case "surfaced":
      me.small = false; me.x = m.x; me.y = m.y; me.vx = me.vy = 0; smallUntil = 0; chamberSeen = false; setSize();
      toast(m.reason || "Tu remontes à la corde jusqu'à la prairie.", 5000); break;
    case "cave_win":
      signing = null; caveFlag = m.flag; showRegister(m.flag, m.register || [], "cave"); $("reg-btn").hidden = false;
      break;
    case "cave_register":
      if (caveFlag) showRegister(caveFlag, m.entries || [], "cave");
      break;
    case "persevered":
      $("persevere").hidden = false; break;
    case "crowned":
      if (!me || roster.get(me.id)?.pseudo !== m.pseudo) toast(`👑 ${m.pseudo} est arrivé au pied de la brèche sans se doper !`, 5000);
      break;
  }
}

// ─────────────────────────────── registre et classement ───────────────────────────────

let cairn = null, signing = null, myFlag = null, caveFlag = null;

// Après avoir signé : rouvrir le registre (bouton ou touche R), liste à jour des signataires.
// Sous terre, celui de la grotte (si on l'a signé), sinon celui du sommet.
function openRegister() {
  if (ws?.readyState !== WebSocket.OPEN) return;
  if (caveFlag && (isUnder() || !myFlag)) ws.send(JSON.stringify({ type: "cave_register_get" }));
  else if (myFlag) ws.send(JSON.stringify({ type: "register_get" }));
}

// Posé sur la brèche, à portée de la boîte du registre (même règle que server.py, at_cairn).
function atCairn() {
  return me && cairn && me.grounded && Math.abs(me.y + PH - map.exit_y) <= 3 && Math.abs(me.x + PW / 2 - cairn.x) <= cairn.reach;
}

// La touffe de lichen, à gauche du trou (grimpeurs de la grotte seulement) ; la corde au fond
// de la salle. Mêmes règles que server.py (near_lichen, near_rope).
function nearLichen() {
  const li = map.cave_mouth?.lichen;
  return !!(me && caveInfo && li && me.grounded && Math.abs(feetY() - floorY()) <= 3 && Math.abs(me.x + bw() / 2 - li.x) <= li.reach);
}
function nearRope() {
  return !!(me && caveInfo && me.grounded && Math.abs(feetY() - caveInfo.bottom) <= 3 && Math.abs(me.x + bw() / 2 - caveInfo.rope.x) <= caveInfo.rope.reach);
}
// Le registre de Casteret, au fond de la salle (même règle que server.py, near_book).
function nearBook() {
  const b = caveInfo?.book;
  return !!(me && b && me.grounded && Math.abs(feetY() - caveInfo.bottom) <= 3 && Math.abs(me.x + bw() / 2 - b.x) <= b.reach);
}
function act() {
  if (!me || ws?.readyState !== WebSocket.OPEN) return;
  if (atCairn()) return startSigning();
  if (nearLichen()) {
    if (eatPending || munching) return;     // une bouchée à la fois
    eatPending = true;
    ws.send(JSON.stringify({ type: "eat" }));
    return;
  }
  if (nearRope()) ws.send(JSON.stringify({ type: "rope" }));
  else if (nearBook()) startCaveSigning();
}

function startSigning() {
  if (!atCairn() || signing || me.won || ws?.readyState !== WebSocket.OPEN) return;
  signWhere = "summit";
  ws.send(JSON.stringify({ type: "sign_start" }));
}
function startCaveSigning() {
  if (!nearBook() || signing || caveFlag || ws?.readyState !== WebSocket.OPEN) return;
  signWhere = "cave";
  ws.send(JSON.stringify({ type: "cave_sign_start" }));
}

function updateSigning() {
  const prompt = $("prompt"), bar = $("signbar");
  let label = null;
  if (atCairn() && !signing && !me.won) label = "Signer le registre du sommet";
  else if (nearLichen() && !munching && !eatPending) label = "Brouter le lichen";
  else if (nearRope()) label = "Remonter à la corde";
  else if (nearBook() && !signing && !caveFlag) label = "Signer le registre de Casteret";
  prompt.hidden = !label;
  if (label) $("prompt-text").textContent = label;
  if (munching) {
    bar.hidden = false; $("signbar-text").textContent = "Tu broutes le lichen…";
    $("signfill").style.width = `${Math.min(1, (localNow() - munching.start) / munching.dur) * 100}%`;
    return;
  }
  bar.hidden = !signing;
  if (!signing) return;
  $("signbar-text").textContent = "Tu signes le registre…";
  const cave = signWhere === "cave";
  if (!(cave ? nearBook() : atCairn())) {
    signing = null; toast(cave ? "Tu t'es éloigné du registre : signature interrompue." : "Tu t'es éloigné du cairn : signature interrompue."); return;
  }
  const k = Math.min(1, (localNow() - signing.start) / signing.dur);
  $("signfill").style.width = `${k * 100}%`;
  if (k >= 1 && !signing.sent) { signing.sent = true; ws.send(JSON.stringify({ type: cave ? "cave_sign" : "sign" })); }
}

function schoolImg(slug) {
  const img = document.createElement("img");
  img.src = `/static/schools/${slug}.png`; img.alt = "";
  return img;
}

// Le classement : textContent uniquement (les pseudos ne sont jamais du HTML).
function renderBoard(top) {
  const ol = $("board");
  ol.replaceChildren();
  for (const [pseudo, school, y, crown] of top) {
    const li = document.createElement("li");
    if (school) li.append(schoolImg(school));
    const name = document.createElement("span"); name.className = "who"; name.textContent = (crown ? "👑 " : "") + pseudo;
    if (crown) li.className = "crown";
    const alt = document.createElement("span"); alt.className = "alt"; alt.textContent = `${altitude(y)} m`;
    li.append(name, alt);
    ol.append(li);
  }
  ol.hidden = !top.length;
}

let signWhere = "summit";
const REGISTERS = {
  summit: ["Registre du sommet", "Brèche de Roland · 2807 m"],
  cave: ["Registre de Casteret", "Grotte glacée · sous le cirque"],
};
function showRegister(flag, entries, where) {
  [$("reg-title").textContent, $("reg-sub").textContent] = REGISTERS[where];
  $("flag").textContent = flag;
  const ol = $("register");
  ol.replaceChildren();
  for (const [pseudo, school, t] of entries) {
    const li = document.createElement("li");
    const time = document.createElement("span"); time.className = "when";
    time.textContent = new Date(t * 1000).toLocaleTimeString("fr-FR", { hour: "2-digit", minute: "2-digit" });
    const name = document.createElement("span"); name.textContent = pseudo;
    li.append(time);
    if (school) li.append(schoolImg(school));
    li.append(name);
    ol.append(li);
  }
  if (!entries.length) {
    const li = document.createElement("li"); li.textContent = "Personne n'a encore signé ici.";
    ol.append(li);
  }
  $("win").hidden = false;
}
$("close-win").addEventListener("click", () => ($("win").hidden = true));
$("reg-btn").addEventListener("click", openRegister);
$("close-persevere").addEventListener("click", () => ($("persevere").hidden = true));

// ─────────────────────────────── happenings ───────────────────────────────

function progressPx(y) {
  const { floor, top } = map.climb;
  return clamp((floor - y) / (floor - top), 0, 1);
}

const rockGeo = roughen(new THREE.IcosahedronGeometry(0.5, 0), 0.12, 3);

function applyEvent(ev, joining) {
  events.push(ev);
  if (!world) return;
  const p = me ? progressPx(me.y + PH) : 0;
  switch (ev.kind) {
    case "wind":
      if (!joining && me && p >= ev.min_progress) toast(`Rafale de vent ${ev.dir > 0 ? "→" : "←"} Accroche-toi !`);
      break;
    case "storm":
      if (!joining) toast("L'orage gronde sur le cirque…");
      break;
    case "gypaete":
      if (!joining) { fauna.gypaete(ev.dir); toast("Un gypaète barbu survole le cirque."); }
      break;
    case "isard":
      if (!joining) { fauna.superLeap(me ? meIdx() : focusIdx); if (me) toast("Un isard te double, cinq corniches par bond. Comment fait-il ?", 5000); }
      break;
    case "rockfall":
      if (joining) break;
      for (let k = 0; k < ev.count; k++) {
        const mesh = new THREE.Mesh(rockGeo, mat(0x6f665e));
        mesh.castShadow = true; mesh.visible = false;
        world.scene.add(mesh);
        rocks.push({ x: ev.x + (Math.random() - 0.5) * 120, y: ev.y - Math.random() * 250, y0: ev.y, vy: 0, delay: k * 0.35, mesh });
      }
      if (me && Math.abs(ev.y - me.y) < 1400) toast("Chute de pierres ! Ça tombe d'en haut…");
      break;
  }
}

function activeWind() {
  if (!me) return 0;
  const now = serverNow(), p = progressPx(me.y + PH);
  let w = 0;
  for (const ev of events) if (ev.kind === "wind" && ev.until > now && p >= ev.min_progress) w += ev.dir * ev.strength * (0.6 + p);
  return w;
}

function updateRocks(dt) {
  hitCooldown -= dt;
  for (const r of rocks) {
    if (r.delay > 0) { r.delay -= dt; continue; }
    r.mesh.visible = true;
    r.vy = Math.min(r.vy + 1200 * dt, 900);
    r.y += r.vy * dt;
    r.mesh.position.set(world.X3(r.x), world.Y3(r.y), 1.7);
    r.mesh.rotation.x += dt * 5; r.mesh.rotation.z += dt * 3;
    if (!me) continue;
    const cx = me.x + PW / 2, cy = me.y + PH / 2;
    if (hitCooldown <= 0 && Math.abs(r.x - cx) < 22 && Math.abs(r.y - cy) < 26) {
      knockVX = (cx >= r.x ? 1 : -1) * 340;
      me.vy = Math.max(me.vy, 60);
      hitCooldown = 1.2;
      toast("Aïe ! Une pierre t'a fait lâcher prise.");
    }
  }
  rocks = rocks.filter((r) => {
    const keep = r.y < r.y0 + 2600 && world.Y3(r.y) > -2;
    if (!keep) world.scene.remove(r.mesh);
    return keep;
  });
}

// ─────────────────────────────── physique ───────────────────────────────

// x d'une corniche à l'instant t (horloge du serveur ; même formule que server.py).
function platX(p, t) {
  return p.kind === "moving" ? p.x + p.amp * Math.sin(2 * Math.PI * t / p.period + p.phase) : p.x;
}

// Sous terre : la roche est solide partout (pas de corniches one-way), et ce sont la vitesse
// de reptation et le saut par défaut qui comptent (le serveur les impose, pas les stats du join).
function caveStep(left, right, jump) {
  const ds = map.default_stats, w = bw(), h = bh();
  const wasGrounded = me.grounded;
  me.vx = ((right ? 1 : 0) - (left ? 1 : 0)) * (me.small ? caveInfo.crawl : ds.speed);
  const nx = clamp(me.x + me.vx * DT, 0, map.width - w);
  if (boxOpen(nx, me.y, w, h)) me.x = nx; else me.vx = 0;
  if (jump && wasGrounded) me.vy = -ds.jump;
  me.vy = Math.min(me.vy + ds.gravity * DT, 1400);
  const dy = me.vy * DT, n = Math.max(1, Math.ceil(Math.abs(dy))), sy = dy / n;
  me.grounded = false;
  for (let i = 0; i < n; i++) {
    if (boxOpen(me.x, me.y + sy, w, h)) { me.y += sy; continue; }
    if (me.vy > 0) me.grounded = true;
    me.vy = 0;
    break;
  }
  if (me.grounded && !wasGrounded) landing = { x: me.x, y: me.y };
  me.on = -1;
  if (!chamberSeen && me.y >= caveInfo.chamber[1]) {
    chamberSeen = true;
    toast("La salle de Casteret. Au fond, contre la glace, un registre…", 7000);
  }
}

function step(wind) {
  const left = keys.has("arrowleft") || keys.has("q") || keys.has("a");
  const right = keys.has("arrowright") || keys.has("d");
  const jump = keys.has(" ") || keys.has("arrowup") || keys.has("z") || keys.has("w");
  if (caveInfo && isUnder()) { simTime += DT; caveStep(left, right, jump); return; }
  const plats = map.platforms, now = localNow();
  const w = bw(), h = bh(), hole = map.cave_mouth?.hole;
  const wasGrounded = me.grounded;
  simTime += DT;
  // Debout sur une corniche mouvante : elle nous emporte.
  if (wasGrounded && me.on >= 0 && plats[me.on].kind === "moving") {
    const p = plats[me.on];
    me.x += platX(p, simTime) - platX(p, simTime - DT);
  }

  const target = ((right ? 1 : 0) - (left ? 1 : 0)) * (me.small && caveInfo ? caveInfo.crawl : stats.speed);
  const onIce = wasGrounded && me.on >= 0 && plats[me.on].kind === "ice";
  if (onIce) me.vx += clamp(target - me.vx, -ICE_ACC * DT, ICE_ACC * DT);
  else me.vx = target;
  // Le vent dévie les sauts ; au sol il ne pousse que sur le verglas.
  me.x += (me.vx + knockVX + wind * (wasGrounded && !onIce ? 0 : 1)) * DT;
  knockVX *= Math.pow(0.03, DT);
  if (me.x < 0 || me.x > map.width - w) { me.x = clamp(me.x, 0, map.width - w); me.vx = 0; }
  if (jump && wasGrounded) { me.vy = -stats.jump; me.grounded = false; }
  me.thrust = me.jetpack && jump && !wasGrounded;
  if (me.thrust) me.vy = Math.max(me.vy - 3400 * DT, -950);   // le jetpack (admins)

  const prevBottom = me.y + h;
  me.vy = Math.min(me.vy + stats.gravity * DT, 1400);
  me.y += me.vy * DT;
  me.grounded = false;
  let on = -1;
  if (me.vy >= 0) {
    for (let i = 0; i < plats.length; i++) {
      const p = plats[i];
      if (crumbleDown[i] > now) continue;
      if (prevBottom > p.y + 0.01 || me.y + h < p.y) continue;
      // Le trou de la grotte : seul un grimpeur rétréci, tout entier au-dessus, y passe.
      if (p.kind === "floor" && hole && me.small && me.x >= hole.x && me.x + w <= hole.x + hole.w) continue;
      const px = platX(p, simTime);
      if (me.x + w > px && me.x < px + p.w) {
        me.y = p.y - h; me.vy = 0; me.grounded = true; on = i;
        break;
      }
    }
  }
  // Un atterrissage peut ne durer qu'un pas de physique (saut maintenu) : l'échantillon
  // à 20 Hz le raterait, et le serveur mesurerait le saut suivant depuis l'ancien sol.
  if (on >= 0 && (!wasGrounded || on !== me.on)) {
    landing = { x: me.x, y: me.y };
    const p = plats[on];
    if (p.kind === "refuge" && !visited.has(on)) {
      visited.add(on);
      toast(`${p.name} · ${altitude(p.y)} m`, 4000);
    }
  }
  if (me.on >= 0 && me.on !== on) crumbleT[me.on] = 0;
  me.on = on;
  if (on >= 0 && plats[on].kind === "crumble") {
    crumbleT[on] += DT;
    if (crumbleT[on] > CRUMBLE_AFTER) { crumbleDown[on] = now + CRUMBLE_DOWN; crumbleT[on] = 0; }
  }
}

function altitude(py) {
  const { floor } = map.climb, a = map.altitude;
  return Math.round(a.bottom + (floor - py) / (floor - map.exit_y) * (a.top - a.bottom));
}

// Dernière plateforme à ou sous les pieds (elles sont triées de bas en haut).
function meIdx(feet = me.y + (me.small ? SH : PH)) {
  const plats = map.platforms;
  let lo = 0, hi = plats.length - 1;
  while (lo < hi) { const mid = (lo + hi + 1) >> 1; if (plats[mid].y >= feet - 1) lo = mid; else hi = mid - 1; }
  return lo;
}

// ─────────────────────────────── rendu ───────────────────────────────

const logoImgs = new Map();
function logoImage(slug) {
  if (!logoImgs.has(slug)) {
    const img = new Image();
    img.src = `/static/schools/${slug}.png`;
    logoImgs.set(slug, img);
  }
  return logoImgs.get(slug);
}

// Le sac de montagne en cuir, aux couleurs de l'école : un écusson cousu sur chaque flanc
// (le grimpeur est vu de profil, il se tourne dans le sens de la marche). Sans école, pas
// de sac.
function patchTexture(school) {
  const c = document.createElement("canvas"); c.width = 256; c.height = 192;
  const tex = new THREE.CanvasTexture(c);
  tex.colorSpace = THREE.SRGBColorSpace;
  const paint = () => {
    const ctx = c.getContext("2d");
    ctx.fillStyle = "#2e1c10"; ctx.beginPath(); ctx.roundRect(4, 4, 248, 184, 26); ctx.fill();
    ctx.setLineDash([10, 8]); ctx.strokeStyle = "#d8b98a"; ctx.lineWidth = 5;     // surpiqûre
    ctx.beginPath(); ctx.roundRect(16, 16, 224, 160, 18); ctx.stroke();
    const img = logoImage(school);
    if (img.complete && img.naturalWidth) {
      const k = Math.min(196 / img.naturalWidth, 120 / img.naturalHeight);
      const w = img.naturalWidth * k, h = img.naturalHeight * k;
      ctx.drawImage(img, (256 - w) / 2, (192 - h) / 2, w, h);
    }
    tex.needsUpdate = true;
  };
  paint();
  logoImage(school).addEventListener("load", paint, { once: true });
  return tex;
}

function makeBackpack(school) {
  const g = new THREE.Group();
  const leather = new THREE.MeshStandardMaterial({ color: 0x7a4a26, roughness: 0.65 });
  const dark = new THREE.MeshStandardMaterial({ color: 0x4e2c14, roughness: 0.7 });
  const body = new THREE.Mesh(new THREE.BoxGeometry(0.34, 0.66, 0.52), leather);
  body.castShadow = true;
  const flap = new THREE.Mesh(new THREE.BoxGeometry(0.38, 0.2, 0.55), dark);
  flap.position.set(0.01, 0.3, 0);
  const pocket = new THREE.Mesh(new THREE.BoxGeometry(0.12, 0.3, 0.36), dark);
  pocket.position.set(-0.22, -0.12, 0);
  const roll = new THREE.Mesh(new THREE.CylinderGeometry(0.11, 0.11, 0.6, 10), new THREE.MeshStandardMaterial({ color: 0xa33b2a, roughness: 0.9 }));
  roll.rotation.x = Math.PI / 2; roll.position.set(0.02, 0.48, 0);                    // la couverture roulée
  g.add(body, flap, pocket, roll);
  for (const y of [-0.27, 0.19]) {                                       // sangles, au-dessus et au-dessous de l'écusson
    const strap = new THREE.Mesh(new THREE.BoxGeometry(0.36, 0.04, 0.54), new THREE.MeshStandardMaterial({ color: 0x2b1a0e }));
    strap.position.y = y; g.add(strap);
  }
  const tex = patchTexture(school);
  for (const sd of [1, -1]) {                                                        // un écusson par flanc
    const patch = new THREE.Mesh(new THREE.PlaneGeometry(0.4, 0.3), new THREE.MeshStandardMaterial({
      map: tex, roughness: 0.8, emissive: 0xffffff, emissiveMap: tex, emissiveIntensity: 0.25 }));
    patch.position.set(0, -0.04, sd * 0.29);
    if (sd < 0) patch.rotation.y = Math.PI;
    g.add(patch);
  }
  // Assez gros et décalé derrière le grimpeur : de profil, l'écusson dépasse de la silhouette.
  g.scale.setScalar(1.3);
  g.position.set(-0.68, 0.85, 0);
  return g;
}

function makeClimber(color, school, opacity = 1, jet = false) {
  const g = new THREE.Group(), turn = new THREE.Group();   // turn : tourné vers la marche
  g.add(turn);
  const tr = opacity < 1;
  const body = new THREE.Mesh(new THREE.CapsuleGeometry(0.4, 0.6, 4, 10),
    new THREE.MeshStandardMaterial({ color: new THREE.Color(color), roughness: 0.6, transparent: tr, opacity }));
  body.position.y = 0.7; body.castShadow = true;
  const lamp = new THREE.Mesh(new THREE.SphereGeometry(0.08, 8, 6), new THREE.MeshBasicMaterial({ color: 0xfff2c8 }));
  lamp.position.set(0.37, 1.22, 0);
  turn.add(body, lamp);
  if (jet) turn.add(makeJetpack());
  else if (school) turn.add(makeBackpack(school));
  g.userData = { turn, face: 1, flame: turn.getObjectByName("flame") };
  return g;
}

function makeJetpack() {
  const g = new THREE.Group();
  const metal = new THREE.MeshStandardMaterial({ color: 0xb8bec6, roughness: 0.3, metalness: 0.8 });
  for (const z of [-0.17, 0.17]) {
    const tank = new THREE.Mesh(new THREE.CylinderGeometry(0.15, 0.15, 0.75, 12), metal);
    tank.position.set(0, 0, z); tank.castShadow = true;
    const cap = new THREE.Mesh(new THREE.SphereGeometry(0.15, 12, 8), metal);
    cap.position.set(0, 0.37, z);
    const nozzle = new THREE.Mesh(new THREE.ConeGeometry(0.1, 0.16, 10), new THREE.MeshStandardMaterial({ color: 0x3b3f46 }));
    nozzle.position.set(0, -0.45, z);
    g.add(tank, cap, nozzle);
  }
  const stripe = new THREE.Mesh(new THREE.BoxGeometry(0.32, 0.08, 0.68), new THREE.MeshStandardMaterial({ color: 0xc8553d }));
  g.add(stripe);
  const flame = new THREE.Group(); flame.name = "flame";
  for (const z of [-0.17, 0.17]) {
    const f = new THREE.Mesh(new THREE.ConeGeometry(0.11, 0.7, 10), new THREE.MeshBasicMaterial({ color: 0xffa531, transparent: true, opacity: 0.9 }));
    f.rotation.x = Math.PI; f.position.set(0, -0.85, z);
    const core = new THREE.Mesh(new THREE.ConeGeometry(0.05, 0.4, 8), new THREE.MeshBasicMaterial({ color: 0xfff3b0 }));
    core.rotation.x = Math.PI; core.position.set(0, -0.72, z);
    flame.add(f, core);
  }
  flame.visible = false;
  g.add(flame);
  g.position.set(-0.6, 0.85, 0);
  return g;
}

// Tourne le grimpeur (doucement) vers la gauche ou la droite.
function faceTo(mesh, dir, dt) {
  if (dir) mesh.userData.face = dir;
  const target = mesh.userData.face > 0 ? 0 : Math.PI;
  const t = mesh.userData.turn;
  t.rotation.y += (target - t.rotation.y) * Math.min(1, dt * 12);
}

// Étiquette sur fond de la couleur du joueur, texte lisible quelle que soit la couleur.
function labelStyle(color) {
  const c = new THREE.Color(color);
  const lum = 0.2126 * c.r + 0.7152 * c.g + 0.0722 * c.b;
  return { bg: color + "d9", color: lum > 0.45 ? "#1f2a33" : "#ffffff" };
}

function makeOther(id, r, x, y, won) {
  const mesh = makeClimber(r.color, r.school, 0.9, r.jet);
  const label = textSprite(r.pseudo, labelStyle(r.color));
  label.scale.multiplyScalar(0.8);
  world.scene.add(mesh, label);
  const o = { pseudo: r.pseudo, color: r.color, x, y, tx: x, ty: y, won, mesh, label, buf: [], vx: 0, vy: 0 };
  if (won) setLabel(label, r.pseudo, true);
  return o;
}

function removeOther(o) {
  world.scene.remove(o.mesh, o.label);
  o.mesh.traverse((c) => { c.geometry?.dispose(); c.material?.map?.dispose(); c.material?.dispose(); });
  o.label.material.map.dispose(); o.label.material.dispose();
}

function placeClimber(mesh, label, x, y, small = false) {
  const w = small ? SW : PW, h = small ? SH : PH;
  mesh.position.set(world.X3(x + w / 2), world.Y3(y + h), 0);
  label.position.set(mesh.position.x, mesh.position.y + (small ? 1.3 : 2.1), 0);
}

function setSize() {
  if (meMesh) meMesh.scale.setScalar(me.small ? 0.5 : 1);
}

function initWorld() {
  renderer = new THREE.WebGLRenderer({ antialias: true });
  renderer.setPixelRatio(Math.min(devicePixelRatio, 2));
  renderer.setSize(innerWidth, innerHeight);
  renderer.shadowMap.enabled = true;
  renderer.shadowMap.type = THREE.PCFSoftShadowMap;
  renderer.toneMapping = THREE.ACESFilmicToneMapping;
  renderer.domElement.id = "game";
  document.body.prepend(renderer.domElement);
  addEventListener("resize", () => renderer.setSize(innerWidth, innerHeight));

  world = createWorld(map);
  if (map.cave_mouth) cave = createCave(world, map);
  fauna = createFauna(world, () => me && toast("Un dahut ! Il s'est retourné pour te regarder… et il est tombé.", 4500));
}

let joinedAt = 0;
function initPlayer() {
  meMesh = makeClimber(choice.color, choice.school, 1, me.jetpack);
  meMesh.userData.turn.children[0].material.emissive = new THREE.Color(choice.color).multiplyScalar(0.15);
  meLabel = textSprite($("pseudo").value, labelStyle(choice.color));
  meLabel.scale.multiplyScalar(0.8);
  world.scene.add(meMesh, meLabel);
  placeClimber(meMesh, meLabel, me.x, me.y);
  joinedAt = localNow();   // la caméra de survol plonge vers le grimpeur
}

// Page d'inscription : la caméra monte 20 s le long des premières corniches, redescend à la
// même vitesse, et recommence. Elle ne dépasse jamais ~50 unités : le haut du parcours
// (et ses surprises) n'est jamais montré avant de jouer.
const ATTRACT_HALF = 20, ATTRACT_HEIGHT = 50;
let focusIdx = 0;
function attractCamera(now) {
  const ph = (now % (2 * ATTRACT_HALF)) / ATTRACT_HALF;          // 0 → 2
  const tri = ph < 1 ? ph : 2 - ph;                               // monte puis redescend
  const f = tri * tri * (3 - 2 * tri);                            // demi-tour en douceur
  const y = 2 + f * ATTRACT_HEIGHT, x = Math.sin(now * 0.07) * 7;
  camPos.set(x * 0.6, y + 3.5, 21);
  camLook.set(x * 0.85, y + 1.5, -4);
  return new THREE.Vector3(x, y, 0);
}

function updateCrumbles(idx, now) {
  const lo = Math.max(1, idx - 25), hi = Math.min(map.platforms.length - 1, idx + 30);
  for (let i = lo; i < hi; i++) {
    if (map.platforms[i].kind !== "crumble") continue;
    const g = world.platGroups[i], base = world.plats3d[i];
    if (crumbleDown[i] > now) {
      const s = now - (crumbleDown[i] - CRUMBLE_DOWN);   // depuis la chute
      g.visible = s < 0.9;
      g.position.set(base.x, base.top - 9 * s * s, 0);
      g.rotation.z = s * 0.8;
    } else {
      g.visible = true; g.rotation.z = 0;
      const shake = crumbleT[i] > 0.12 ? Math.sin(now * 70) * 0.05 : 0;
      g.position.set(base.x + shake, base.top, 0);
    }
  }
}

function updateMoving(idx) {
  const t = serverNow(), lo = Math.max(1, idx - 25), hi = Math.min(map.platforms.length - 1, idx + 30);
  for (let i = lo; i < hi; i++) {
    const p = map.platforms[i];
    if (p.kind !== "moving") continue;
    world.platGroups[i].position.x = world.X3(platX(p, t) + p.w / 2);
  }
}

function drawAltimeter() {
  const c = $("altimeter"), ctx = c.getContext("2d");
  const h = c.height = c.clientHeight * 2, w = c.width = c.clientWidth * 2;
  const { floor } = map.climb, top = map.exit_y;
  const Y = (py) => Math.min(h - 12, 12 + (py - top) / (floor - top) * (h - 24));
  ctx.clearRect(0, 0, w, h);
  ctx.fillStyle = "rgba(0,0,0,.35)"; ctx.beginPath(); ctx.roundRect(w / 2 - 5, 6, 10, h - 12, 5); ctx.fill();
  ctx.fillStyle = "rgba(255,255,255,.6)";
  for (const p of map.platforms) if (p.kind === "refuge") ctx.fillRect(w / 2 - 10, Y(p.y), 20, 2);
  // Chacun avec sa couleur ; ceux qui sont sortis ont un liseré or.
  for (const o of others.values()) {
    ctx.fillStyle = o.color; ctx.strokeStyle = o.won ? "#ffd54a" : "rgba(0,0,0,.5)"; ctx.lineWidth = o.won ? 3 : 1.5;
    ctx.beginPath(); ctx.arc(w / 2, Y(o.y + PH), 5, 0, 7); ctx.fill(); ctx.stroke();
  }
  ctx.fillStyle = choice.color; ctx.strokeStyle = "#fff"; ctx.lineWidth = 3;
  ctx.beginPath(); ctx.arc(w / 2, Y(feetY()), 7, 0, 7); ctx.fill(); ctx.stroke();
}

// Les autres joueurs sont affichés INTERP_DELAY dans le passé, interpolés entre deux
// snapshots horodatés par le serveur : mouvement continu, quelle que soit la cadence d'images
// et malgré la gigue du réseau. Au-delà du dernier snapshot, on prolonge un peu (100 ms max).
const INTERP_DELAY = 0.15;
let renderT = 0;
function interpolate(o, t) {
  const b = o.buf;
  if (!b.length) return;
  let i = b.length - 1;
  while (i > 0 && b[i - 1][0] > t) i--;
  const [t1, x1, y1] = b[i];
  if (i > 0 && t <= t1) {
    const [t0, x0, y0] = b[i - 1];
    const k = t1 > t0 ? Math.max(0, (t - t0) / (t1 - t0)) : 1;
    if (Math.abs(x1 - x0) + Math.abs(y1 - y0) > 600) { o.x = x1; o.y = y1; }   // téléport : pas de glissade
    else { o.x = x0 + (x1 - x0) * k; o.y = y0 + (y1 - y0) * k; }
    o.vx = (x1 - x0) / Math.max(1e-3, t1 - t0); o.vy = (y1 - y0) / Math.max(1e-3, t1 - t0);
  } else if (t > t1) {
    const ex = Math.min(t - t1, 0.1);
    o.x = x1 + o.vx * ex; o.y = y1 + o.vy * ex;
  } else { o.x = x1; o.y = y1; }
}

function draw(dt) {
  const now = localNow();
  renderT = serverNow() - INTERP_DELAY;
  if (!world) return;
  let focus, idx;
  if (me) {
    placeClimber(meMesh, meLabel, me.x, me.y, me.small);
    idx = meIdx();
  } else {
    focus = attractCamera(now);
    idx = focusIdx = meIdx(map.platforms[0].y - focus.y / 0.05);
  }
  // Sous terre, les étiquettes passent devant la roche (sinon le plafond des boyaux les coupe).
  const labelsOnTop = caveK > 0.5;
  if (meLabel) meLabel.material.depthTest = !labelsOnTop;
  for (const o of others.values()) {
    o.label.material.depthTest = !labelsOnTop;
    interpolate(o, renderT);
    placeClimber(o.mesh, o.label, o.x, o.y, o.small);
  }
  updateCrumbles(idx, now);
  updateMoving(idx);
  if (me) faceTo(meMesh, Math.sign(Math.round(me.vx)), dt);
  for (const o of others.values()) faceTo(o.mesh, Math.abs(o.vx) > 20 ? Math.sign(o.vx) : 0, dt);
  // Flammes du jetpack : en poussée (moi), ou quand un admin monte vite (les autres).
  const flick = 0.8 + Math.random() * 0.4;
  if (me && meMesh.userData.flame) { meMesh.userData.flame.visible = !!me.thrust; meMesh.userData.flame.scale.y = flick; }
  for (const o of others.values()) {
    const f = o.mesh.userData.flame;
    if (f) { f.visible = o.vy < -150; f.scale.y = flick; }
  }
  updateRocks(dt);

  // Caméra légèrement de biais, en contre-plongée douce : on voit la paroi monter.
  const p = me ? meMesh.position : focus;
  caveK += ((me && isUnder() ? 1 : 0) - caveK) * Math.min(1, dt * 3);
  if (me) {
    const swoop = now - joinedAt < 3;   // juste après le join : on plonge depuis le survol
    // Sous terre : caméra rapprochée, à hauteur des boyaux.
    const cz = 17 - 8 * caveK, cy = 3.2 - 2.2 * caveK, ly = 2.2 - 1.9 * caveK;
    camPos.lerp(new THREE.Vector3(p.x * (0.55 + 0.4 * caveK), p.y + cy, cz), 1 - Math.pow(swoop ? 0.3 : 0.02, dt));
    camLook.lerp(new THREE.Vector3(p.x * (0.8 + 0.2 * caveK), p.y + ly, -2), 1 - Math.pow(swoop ? 0.2 : 0.01, dt));
    // Jamais plus de quelques unités de retard : en chute libre, le grimpeur reste à l'écran.
    if (!swoop) {
      const cy = 3.2 - 2.2 * caveK, ly = 2.2 - 1.9 * caveK;
      camPos.y = clamp(camPos.y, p.y + cy - 2.5, p.y + cy + 2.5);
      camLook.y = clamp(camLook.y, p.y + ly - 2, p.y + ly + 2);
    }
  }
  world.camera.position.copy(camPos); world.camera.lookAt(camLook);

  const sNow = serverNow();
  events = events.filter((e) => e.until > sNow);
  const storm = events.some((e) => e.kind === "storm") ? 1 : 0;
  world.update(dt, { now: sNow, player: p, stormTarget: storm, wind: currentWind, cave: caveK });
  fauna.update(dt, { me: p, meIdx: idx, time: now });
  renderer.render(world.scene, world.camera);
  if (!me) return;

  const sl = $("small-left");
  sl.hidden = !me.small;
  if (me.small) sl.textContent = `🌿 rétréci : ${Math.max(0, smallUntil - serverNow()).toFixed(0)} s`;
  const prog = progressPx(feetY());
  const z = map.zones.filter((zz) => prog >= zz.from).length - 1;
  if (isUnder()) $("zone").textContent = "Grotte de Casteret";
  else if (z !== zone || $("zone").textContent !== map.zones[z].name) {
    if (zone >= 0) toast(map.zones[z].name, 3000);
    zone = z; $("zone").textContent = map.zones[z].name;
  }
  $("altitude").textContent = `${altitude(feetY())} m`;
  updateSigning();
  if (now - lastAlti > 0.1) { lastAlti = now; drawAltimeter(); }
}

// Fin du lichen : on reprend sa taille de soi-même si la roche le permet (comme le serveur,
// shrink_expiry), sinon on attend que la faille nous recrache (« expelled »).
function localGrow() {
  if (!me.small || !smallUntil || serverNow() < smallUntil) return;
  const bx = clamp(me.x - (PW - SW) / 2, 0, map.width - PW), by = me.y - (PH - SH);
  if (!boxOpen(bx, by, PW, PH)) return;
  me.small = false; me.x = bx; me.y = by; smallUntil = 0; setSize();
  if (ws.readyState === WebSocket.OPEN) ws.send(JSON.stringify({ type: "grow" }));
}

function frame(t) {
  const dt = Math.min(0.1, last ? (t - last) / 1000 : 0); last = t;
  if (!me) { draw(dt); requestAnimationFrame(frame); return; }
  localGrow();
  acc += dt; sendAcc += dt;
  currentWind = activeWind();
  simTime = serverNow() - acc;
  while (acc >= DT) {
    step(currentWind); acc -= DT;
    if (landing && ws.readyState === WebSocket.OPEN) sendPos(landing);
    landing = null;
  }
  if (sendAcc >= SEND_EVERY && ws.readyState === WebSocket.OPEN) {
    sendAcc = 0;
    sendPos(me);
  }
  draw(dt);
  requestAnimationFrame(frame);
}

function sendPos(p) {
  ws.send(JSON.stringify({ type: "pos", x: +p.x.toFixed(1), y: +p.y.toFixed(1) }));
}
