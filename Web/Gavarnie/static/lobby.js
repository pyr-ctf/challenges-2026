// Page d'accueil leurre, servie sans code d'équipe valide : le même menu et le même décor
// (bas du cirque seulement, /lobby.json), mais le bouton reste grisé. Rien du challenge ici :
// ni la vraie carte, ni les stats, ni le protocole, ni les autres grimpeurs (pas de WebSocket).
import { THREE } from "./util.js";
import { createWorld } from "./world.js";
import { createFauna } from "./fauna.js";
import { initMenu, loadChoice } from "./menu.js";

const $ = (id) => document.getElementById(id);
const choice = { school: "", color: "#c8553d" };
loadChoice(choice);
initMenu(choice);
$("join-form").addEventListener("submit", (e) => e.preventDefault());

const HALF = 20, HEIGHT = 50;                      // même caméra de survol que le jeu
const camPos = new THREE.Vector3(), camLook = new THREE.Vector3();
let renderer, world, fauna, map, last = 0;

function camera(now) {
  const ph = (now % (2 * HALF)) / HALF, tri = ph < 1 ? ph : 2 - ph, f = tri * tri * (3 - 2 * tri);
  const y = 2 + f * HEIGHT, x = Math.sin(now * 0.07) * 7;
  camPos.set(x * 0.6, y + 3.5, 21); camLook.set(x * 0.85, y + 1.5, -4);
  return new THREE.Vector3(x, y, 0);
}

function idxAt(feet) {
  const plats = map.platforms;
  let lo = 0, hi = plats.length - 1;
  while (lo < hi) { const mid = (lo + hi + 1) >> 1; if (plats[mid].y >= feet - 1) lo = mid; else hi = mid - 1; }
  return lo;
}

function frame(t) {
  const dt = Math.min(0.1, last ? (t - last) / 1000 : 0); last = t;
  const now = performance.now() / 1000, focus = camera(now);
  world.camera.position.copy(camPos); world.camera.lookAt(camLook);
  world.update(dt, { now: Date.now() / 1000, player: focus, stormTarget: 0, wind: 0 });
  fauna.update(dt, { me: focus, meIdx: idxAt(map.platforms[0].y - focus.y / 0.05), time: now });
  renderer.render(world.scene, world.camera);
  requestAnimationFrame(frame);
}

(async function boot() {
  map = await (await fetch("/lobby.json")).json();
  try {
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
    fauna = createFauna(world, () => {});
  } catch (err) { console.error(err); return; }
  requestAnimationFrame(frame);
})();
