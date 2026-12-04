// Outils partagés par le rendu (world.js, fauna.js, game.js).
import * as THREE from "./vendor/three.module.min.js";

export { THREE };
export const S = 0.05;   // 1 px de la carte = 0,05 unité 3D

// Bruit déterministe sur la position : deux sommets confondus bougent pareil (pas de fissure).
export function hash(x, y, z) {
  const s = Math.sin(x * 127.1 + y * 311.7 + z * 74.7) * 43758.5453;
  return (s - Math.floor(s)) * 2 - 1;
}
export const key = (v) => Math.round(v * 100);

// Bruit de valeur 2D lissé, dans [-1, 1].
export function noise2(x, y) {
  const xi = Math.floor(x), yi = Math.floor(y), xf = x - xi, yf = y - yi;
  const u = xf * xf * (3 - 2 * xf), v = yf * yf * (3 - 2 * yf);
  const a = hash(xi, yi, 0), b = hash(xi + 1, yi, 0), c = hash(xi, yi + 1, 0), d = hash(xi + 1, yi + 1, 0);
  return a + (b - a) * u + (c - a) * v + (a - b - c + d) * u * v;
}

export function roughen(geo, amp, seed, keepAbove = Infinity) {
  const pos = geo.attributes.position;
  for (let i = 0; i < pos.count; i++) {
    const x = pos.getX(i), y = pos.getY(i), z = pos.getZ(i);
    if (y >= keepAbove - 1e-4) continue;          // dessus des corniches : plat
    const a = key(x) + seed, b = key(y) + seed * 3, c = key(z) - seed;
    pos.setXYZ(i, x + hash(a, b, c) * amp, y + hash(b, c, a) * amp, z + hash(c, a, b) * amp);
  }
  geo.computeVertexNormals();
  return geo;
}

const mats = new Map();
export function mat(color, opts = {}) {
  const k = color + JSON.stringify(opts);
  if (!mats.has(k)) mats.set(k, new THREE.MeshStandardMaterial({ color, roughness: 0.95, flatShading: true, ...opts }));
  return mats.get(k);
}

export function mulberry32(a) {
  return () => {
    a |= 0; a = (a + 0x6d2b79f5) | 0;
    let t = Math.imul(a ^ (a >>> 15), 1 | a);
    t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t;
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
  };
}

export const clamp = (v, a, b) => Math.min(b, Math.max(a, v));
export function smooth(a, b, x) {
  const t = clamp((x - a) / (b - a), 0, 1);
  return t * t * (3 - 2 * t);
}

let dot = null;
export function dotTexture() {   // point rond et flou (sinon les particules sont des carrés)
  if (dot) return dot;
  const c = document.createElement("canvas"); c.width = c.height = 32;
  const ctx = c.getContext("2d");
  const g = ctx.createRadialGradient(16, 16, 0, 16, 16, 16);
  g.addColorStop(0, "rgba(255,255,255,1)"); g.addColorStop(1, "rgba(255,255,255,0)");
  ctx.fillStyle = g; ctx.fillRect(0, 0, 32, 32);
  return (dot = new THREE.CanvasTexture(c));
}

export function makePoints(n, color, size, opacity, gen, extra = {}) {
  const arr = new Float32Array(n * 3);
  for (let i = 0; i < n; i++) arr.set(gen(i), i * 3);
  const geo = new THREE.BufferGeometry();
  geo.setAttribute("position", new THREE.BufferAttribute(arr, 3));
  return new THREE.Points(geo, new THREE.PointsMaterial({
    color, size, transparent: true, opacity, depthWrite: false, map: dotTexture(), ...extra }));
}

export function textSprite(text, { size = 28, color = "#fff", bg = "rgba(0,0,0,.45)" } = {}) {
  const canvas = document.createElement("canvas");
  canvas.width = 512; canvas.height = 96;
  const tex = new THREE.CanvasTexture(canvas);
  tex.colorSpace = THREE.SRGBColorSpace;
  const sprite = new THREE.Sprite(new THREE.SpriteMaterial({ map: tex, depthWrite: false, transparent: true }));
  sprite.userData = { canvas, tex, size, color, bg };
  sprite.scale.set(5.3, 1, 1);
  sprite.renderOrder = 10;
  setLabel(sprite, text, false);
  return sprite;
}

// Texte dessiné sur un canvas (fillText) : un pseudo n'est jamais interprété comme du HTML.
export function setLabel(sprite, text, won) {
  const { canvas, tex, size, color, bg } = sprite.userData;
  const ctx = canvas.getContext("2d");
  ctx.clearRect(0, 0, canvas.width, canvas.height);
  const label = (won ? "★ " : "") + text;
  ctx.font = `600 ${size * 1.6}px system-ui, sans-serif`;
  const w = Math.min(canvas.width - 8, ctx.measureText(label).width + 36);
  ctx.fillStyle = bg;
  ctx.beginPath(); ctx.roundRect((canvas.width - w) / 2, 14, w, 68, 34); ctx.fill();
  ctx.fillStyle = won ? "#ffd54a" : color;
  ctx.textAlign = "center"; ctx.textBaseline = "middle";
  ctx.fillText(label, canvas.width / 2, 49);
  tex.needsUpdate = true;
}

// Panneau de bois (texte peint), pour les refuges et le poteau indicateur.
export function boardTexture(lines, { w = 512, h = 160, bg = "#7a5233", fg = "#f6ecd6" } = {}) {
  const c = document.createElement("canvas"); c.width = w; c.height = h;
  const ctx = c.getContext("2d");
  ctx.fillStyle = bg; ctx.fillRect(0, 0, w, h);
  for (let i = 0; i < 14; i++) {   // veinure du bois
    ctx.strokeStyle = `rgba(0,0,0,${0.05 + Math.random() * 0.08})`;
    ctx.beginPath(); ctx.moveTo(0, Math.random() * h); ctx.lineTo(w, Math.random() * h); ctx.stroke();
  }
  ctx.strokeStyle = "rgba(0,0,0,.35)"; ctx.lineWidth = 8; ctx.strokeRect(4, 4, w - 8, h - 8);
  ctx.fillStyle = fg; ctx.textAlign = "center"; ctx.textBaseline = "middle";
  lines.forEach((l, i) => {
    // Police réduite si besoin pour que le texte tienne dans la planche (jamais rogné).
    let size = h / (lines.length + 0.6) * (i === 0 ? 1 : 0.78);
    ctx.font = `${i === 0 ? 700 : 500} ${size}px Georgia, serif`;
    const fit = (w - 48) / ctx.measureText(l).width;
    if (fit < 1) { size = Math.floor(size * fit); ctx.font = `${i === 0 ? 700 : 500} ${size}px Georgia, serif`; }
    ctx.fillText(l, w / 2, h / (lines.length + 1) * (i + 1));
  });
  const tex = new THREE.CanvasTexture(c);
  tex.colorSpace = THREE.SRGBColorSpace;
  return tex;
}
