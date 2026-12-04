// Les habitants du cirque : isards (qui sautent bien plus haut que toi...), un dahut,
// brebis et patou, marmottes, vautours fauves, chocards, et le gypaète barbu (happening).
import { THREE, mat, clamp } from "./util.js";

const rand = (a, b) => a + Math.random() * (b - a);

function box(w, h, d, color, x = 0, y = 0, z = 0, opts) {
  const m = new THREE.Mesh(new THREE.BoxGeometry(w, h, d), mat(color, opts));
  m.position.set(x, y, z); m.castShadow = true;
  return m;
}

// side : 0 pour un isard ; +1 / -1 pour un dahut, dont les pattes de ce côté (z > 0 ou
// z < 0) sont plus courtes.
function makeIsard(side = 0) {
  const g = new THREE.Group(), legs = [];
  const coat = side ? 0xb59466 : 0xa77b4f;
  g.add(box(0.95, 0.42, 0.36, coat, 0, 0.78));                 // corps fauve
  g.add(box(0.8, 0.12, 0.32, 0xe8dcc6, 0, 0.58));             // ventre clair
  g.add(box(0.08, 0.4, 0.34, 0x3a2a1e, -0.1, 0.8));           // bande sombre
  const neck = box(0.2, 0.42, 0.2, coat, 0.44, 1.02); neck.rotation.z = -0.45; g.add(neck);
  const head = new THREE.Group(); head.position.set(0.6, 1.22, 0);
  head.add(box(0.34, 0.2, 0.2, 0xe8dcc6, 0.05, 0));           // masque clair...
  head.add(box(0.3, 0.06, 0.21, 0x2a1d14, 0.07, 0.02));       // ... barré de noir
  for (const s of [-1, 1]) {
    const horn = new THREE.Mesh(new THREE.CylinderGeometry(0.02, 0.03, 0.26), mat(0x1a1410));
    horn.position.set(-0.05, 0.2, s * 0.06); horn.rotation.z = 0.35;
    head.add(horn);
  }
  g.add(head);
  for (const [x, z] of [[0.34, 0.12], [0.34, -0.12], [-0.34, 0.12], [-0.34, -0.12]]) {
    const len = side && Math.sign(z) === side ? 0.3 : 0.56;    // le dahut : deux pattes courtes
    const pivot = new THREE.Group(); pivot.position.set(x, 0.58, z);
    pivot.add(box(0.08, len, 0.08, 0x4a3426, 0, -len / 2));
    g.add(pivot); legs.push(pivot);
  }
  g.add(box(0.12, 0.1, 0.1, 0x3a2a1e, -0.5, 0.88));
  if (side) g.add(box(0.08, 0.16, 0.08, 0xe8dcc6, 0.7, 1.02));   // une barbichette
  g.userData = { legs, head };
  if (!side) return g;
  // Le corps penche du côté des pattes courtes : posé à plat, il tient debout de travers.
  const lean = new THREE.Group();
  lean.add(g); g.rotation.x = side * 0.42; g.position.y = -0.05;
  lean.userData = { legs, head, body: g };
  return lean;
}

function makeSheep() {
  const g = new THREE.Group();
  const wool = new THREE.Mesh(new THREE.IcosahedronGeometry(0.5, 0), mat(0xf1efe6));
  wool.scale.set(1.35, 0.95, 0.95); wool.position.y = 0.72; wool.castShadow = true;
  g.add(wool);
  const head = box(0.3, 0.3, 0.26, 0x2a2622, 0.62, 0.82); g.add(head);
  for (const s of [-1, 1]) g.add(box(0.06, 0.06, 0.18, 0x2a2622, 0.56, 0.92, s * 0.18));
  for (const [x, z] of [[0.3, 0.18], [0.3, -0.18], [-0.3, 0.18], [-0.3, -0.18]]) g.add(box(0.08, 0.42, 0.08, 0x2a2622, x, 0.21, z));
  g.userData = { head };
  return g;
}

function makePatou() {
  const g = new THREE.Group();
  g.add(box(1.05, 0.5, 0.42, 0xf4f1e8, 0, 0.72));
  const head = new THREE.Group(); head.position.set(0.62, 0.98, 0);
  head.add(box(0.36, 0.32, 0.32, 0xf4f1e8));
  head.add(box(0.2, 0.14, 0.18, 0xe8e2d4, 0.24, -0.06));
  head.add(box(0.06, 0.06, 0.08, 0x111111, 0.35, -0.02));
  for (const s of [-1, 1]) head.add(box(0.1, 0.18, 0.06, 0xcfc4ae, -0.05, 0.02, s * 0.19));
  g.add(head);
  for (const [x, z] of [[0.38, 0.14], [0.38, -0.14], [-0.38, 0.14], [-0.38, -0.14]]) g.add(box(0.12, 0.48, 0.12, 0xf4f1e8, x, 0.24, z));
  const tail = box(0.4, 0.12, 0.12, 0xf4f1e8, -0.62, 0.9); tail.rotation.z = 0.6; g.add(tail);
  g.userData = { head, tail };
  return g;
}

function makeMarmot() {
  const g = new THREE.Group();
  const body = new THREE.Mesh(new THREE.CapsuleGeometry(0.18, 0.28, 3, 8), mat(0x8a6a45));
  body.position.y = 0.32; body.castShadow = true; g.add(body);
  const head = new THREE.Mesh(new THREE.SphereGeometry(0.14, 8, 6), mat(0x6e5236));
  head.position.y = 0.66; g.add(head);
  g.add(box(0.1, 0.05, 0.08, 0xd8cbb4, 0.12, 0.62));
  return g;
}

function makeBird({ span, body, wing, head, tail = 0 }) {
  const g = new THREE.Group(), roll = new THREE.Group();
  g.add(roll);
  const b = new THREE.Mesh(new THREE.CapsuleGeometry(span * 0.06, span * 0.22, 3, 6), mat(body));
  b.rotation.z = Math.PI / 2; roll.add(b);
  const h = new THREE.Mesh(new THREE.SphereGeometry(span * 0.055, 6, 5), mat(head));
  h.position.x = span * 0.2; roll.add(h);
  const wings = [];
  for (const s of [-1, 1]) {
    const pivot = new THREE.Group();
    const w = new THREE.Mesh(new THREE.BoxGeometry(span * 0.22, span * 0.012, span * 0.48), mat(wing));
    w.position.z = s * span * 0.24;
    pivot.add(w); roll.add(pivot); wings.push([pivot, s]);
  }
  if (tail) {
    const t = new THREE.Mesh(new THREE.BoxGeometry(span * 0.16, span * 0.01, span * 0.12), mat(tail));
    t.position.x = -span * 0.22; roll.add(t);
  }
  g.userData = { roll, wings };
  return g;
}

// Oriente un modèle tourné vers +x dans la direction (dx, dz).
function face(obj, dx, dz) { obj.rotation.y = Math.atan2(-dz, dx); }

export function createFauna(world, onDahut) {
  const { scene, plats3d } = world;
  const N = () => plats3d.length;   // change à chaque remodelage du cirque
  const standable = (i) => i > 0 && i < N() - 1 && plats3d[i].kind !== "moving";
  // Une corniche fixe près de i (les isards ne montent pas sur les corniches mouvantes).
  const fixedNear = (i) => {
    i = clamp(i, 1, N() - 2);
    for (let d = 0; d < 6; d++) { if (standable(i + d)) return i + d; if (standable(i - d)) return i - d; }
    return 1;
  };

  // ── Isards : ils vivent sur les corniches autour du joueur et sautent sans effort.
  const isards = Array.from({ length: 5 }, () => {   // + 1 dahut : 6 bêtes autour du joueur
    const m = makeIsard(); scene.add(m);
    return { m, idx: -1, off: 0, leap: null, wait: rand(1, 5), queue: [] };
  });
  const spot = (i, off) => {
    const p = plats3d[i];
    return new THREE.Vector3(p.x + clamp(off, -0.4, 0.4) * p.w, p.top, -0.75);
  };
  function leapTo(a, to, dur) {
    const from = a.m.position.clone(), off = rand(-0.4, 0.4), dest = spot(to, off);
    a.leap = { from, dest, t: 0, dur, h: Math.max(1.2, dest.y - from.y + 1.5) };
    a.idx = to; a.off = off;
    a.m.scale.x = dest.x >= from.x ? 1 : -1;
  }

  // ── Le dahut (1 sur 10) : il arpente sa corniche dans son sens ; s'il se retourne (au
  // bord, ou quand un grimpeur approche), il perd l'équilibre et dégringole.
  const dahuts = Array.from({ length: 1 }, () => {
    const side = Math.random() < 0.5 ? 1 : -1;
    const m = makeIsard(side); scene.add(m);
    return { m, side, idx: -1, dir: 1, state: "walk", t: 0, vy: 0, spin: 0, x: 0, y: 0 };
  });
  const platBelow = (x, y) => {   // la corniche fixe la plus haute sous (x, y)
    for (let j = plats3d.length - 2; j >= 0; j--) {
      const p = plats3d[j];
      if (p.kind !== "moving" && p.top < y - 0.05 && Math.abs(x - p.x) < p.w / 2) return j;
    }
    return 0;
  };
  let lastDahutToast = -1e9;

  // ── Brebis en estive et leur patou, dans la prairie du fond.
  const sheep = Array.from({ length: 16 }, () => {
    const m = makeSheep(); scene.add(m);
    m.position.set(rand(-14, 12), 0, rand(-18, -4));
    return { m, heading: rand(0, Math.PI * 2), speed: 0, timer: rand(0, 4), graze: true };
  });
  const patou = { m: makePatou(), sit: false };
  patou.m.position.set(6, 0, -8); scene.add(patou.m);

  // ── Marmottes, près des blocs.
  const marmots = Array.from({ length: 7 }, () => {
    const m = makeMarmot(); scene.add(m);
    m.position.set(rand(-20, 20), -0.7, rand(-16, -3));
    return { m, up: false, timer: rand(1, 6) };
  });

  // ── Vautours fauves qui spiralent au-dessus du grimpeur, chocards près des parois.
  const vultures = Array.from({ length: 5 }, (_, i) => {
    const m = makeBird({ span: 2.6, body: 0x7b5a3a, wing: 0x4a3626, head: 0xe8dcc8, tail: 0x4a3626 });
    scene.add(m);
    return { m, a: rand(0, 6.28), r: rand(7, 16), sp: rand(0.15, 0.3) * (i % 2 ? 1 : -1), dy: 12 + i * 4, cx: rand(-12, 12), cz: rand(-14, -6) };
  });
  const choughs = Array.from({ length: 11 }, () => {
    const m = makeBird({ span: 0.55, body: 0x111214, wing: 0x16171a, head: 0x111214 });
    m.add(box(0.06, 0.025, 0.03, 0xf2c230, 0.16, 0, 0));
    scene.add(m);
    return { m, ph: rand(0, 6.28), ox: rand(-3, 3), oy: rand(-1.5, 1.5), oz: rand(-2, 2) };
  });
  const flock = { x: 0, y: 8, z: -8, tx: 0, ty: 8, timer: 0 };

  // ── Le gypaète barbu : n'apparaît que lors du happening.
  const gyp = makeBird({ span: 4.2, body: 0xc77d3c, wing: 0x33363b, head: 0xe9d8b8, tail: 0x33363b });
  gyp.visible = false; scene.add(gyp);
  let gypFlight = null;

  function update(dt, { me, meIdx, time }) {
    // Isards
    for (const a of isards) {
      if (a.idx < 0 || (Math.abs(a.idx - meIdx) > 20 && !a.leap && !a.queue.length)) {     // trop loin : il réapparaît près de toi
        a.idx = fixedNear(meIdx + Math.round(rand(-5, 10)));
        a.off = rand(-0.4, 0.4); a.leap = null; a.queue = [];
        a.m.position.copy(spot(a.idx, a.off));
      }
      if (a.leap) {
        const L = a.leap; L.t += dt / L.dur;
        const s = Math.min(1, L.t);
        a.m.position.lerpVectors(L.from, L.dest, s);
        a.m.position.y += 4 * L.h * s * (1 - s) * (L.dest.y > L.from.y ? 1 : 0.5);
        a.m.userData.legs.forEach((l, k) => (l.rotation.z = (k < 2 ? -1 : 1) * 0.9 * Math.sin(s * Math.PI)));
        if (s >= 1) { a.leap = null; a.m.userData.legs.forEach((l) => (l.rotation.z = 0)); a.wait = a.queue.length ? 0.15 : rand(2, 7); }
      } else {
        a.wait -= dt;
        a.m.userData.head.rotation.z = Math.sin(time * 1.5 + a.idx) * 0.15;
        if (a.wait <= 0) {
          if (a.queue.length) leapTo(a, fixedNear(a.queue.shift()), 0.75);
          else leapTo(a, fixedNear(a.idx + (Math.round(rand(-3, 3)) || 1)), rand(0.6, 0.9));
        }
      }
    }

    // Dahut
    for (const d of dahuts) {
      const body = d.m.userData.body, legs = d.m.userData.legs;
      if (d.idx < 0 || (Math.abs(d.idx - meIdx) > 22 && d.state === "walk")) {
        d.idx = fixedNear(meIdx + Math.round(rand(-3, 8)));
        const p = plats3d[d.idx];
        d.x = p.x; d.y = p.top; d.state = "walk"; d.dir = d.side; body.rotation.z = 0;
      }
      const p = plats3d[d.idx];
      d.t += dt;
      if (d.state === "walk") {
        d.x += d.dir * 0.7 * dt;
        legs.forEach((l, k) => (l.rotation.z = Math.sin(time * 9 + k * Math.PI / 2) * 0.5));
        const nearMe = Math.hypot(d.x - me.x, d.y - me.y) < 2.6;
        if (Math.abs(d.x - p.x) > p.w / 2 - 0.5 || nearMe) {
          d.state = "turn"; d.t = 0;
          if (nearMe && time - lastDahutToast > 40) { lastDahutToast = time; onDahut?.(); }
        }
      } else if (d.state === "turn") {          // il se retourne...
        d.m.rotation.y = (d.dir > 0 ? 0 : Math.PI) + Math.min(1, d.t / 0.5) * Math.PI * 0.6;
        body.rotation.x = d.side * (0.42 + d.t * 1.6);   // ... et penche de plus en plus
        if (d.t > 0.5) { d.state = "topple"; d.t = 0; }
      } else if (d.state === "topple") {        // ... et bascule sur le flanc
        body.rotation.x = d.side * Math.min(Math.PI / 2 + 0.3, 1.22 + d.t * 4);
        if (d.t > 0.35) { d.state = "tumble"; d.t = 0; d.vy = 2; d.spin = rand(4, 8) * d.side; }
      } else if (d.state === "tumble") {        // ... et dégringole, en roulé-boulé
        d.vy -= 25 * dt; d.y += d.vy * dt; d.x += d.dir * 1.2 * dt;
        body.rotation.x += d.spin * dt;
        const j = platBelow(d.x, d.y + 0.5);
        if (d.vy < 0 && d.y <= plats3d[j].top) {
          d.y = plats3d[j].top; d.idx = j; d.state = "dazed"; d.t = 0;
          d.x = clamp(d.x, plats3d[j].x - plats3d[j].w / 2 + 0.4, plats3d[j].x + plats3d[j].w / 2 - 0.4);
        }
      } else if (d.state === "dazed") {         // sonné, il gigote, puis se relève
        body.rotation.x = d.side * (Math.PI / 2) + Math.sin(d.t * 14) * 0.15 * Math.max(0, 1.5 - d.t);
        legs.forEach((l, k) => (l.rotation.z = Math.sin(d.t * 20 + k) * 0.8));
        if (d.t > 2) {
          body.rotation.x = d.side * 0.42; d.dir = d.side; d.state = "walk"; d.t = 0;
          d.m.rotation.y = d.dir > 0 ? 0 : Math.PI;
          legs.forEach((l) => (l.rotation.z = 0));
        }
      }
      if (d.state === "walk") d.m.rotation.y = d.dir > 0 ? 0 : Math.PI;
      d.m.position.set(d.x, d.y, -0.6);
    }

    // Brebis et patou
    let cx = 0, cz = 0;
    for (const s of sheep) {
      s.timer -= dt;
      if (s.timer <= 0) {
        s.graze = Math.random() < 0.55; s.timer = rand(2, 7);
        s.heading += rand(-1.2, 1.2); s.speed = s.graze ? 0 : rand(0.4, 0.9);
      }
      const p = s.m.position;
      p.x += Math.cos(s.heading) * s.speed * dt; p.z += Math.sin(s.heading) * s.speed * dt;
      if (Math.abs(p.x) > 18 || p.z < -20 || p.z > -2) { s.heading += Math.PI; p.x = clamp(p.x, -18, 18); p.z = clamp(p.z, -20, -2); }
      face(s.m, Math.cos(s.heading), Math.sin(s.heading));
      s.m.userData.head.position.y = s.graze ? 0.55 + Math.sin(time * 4 + p.x) * 0.03 : 0.82;
      cx += p.x; cz += p.z;
    }
    cx /= sheep.length; cz /= sheep.length;
    {
      const p = patou.m.position, dx = cx + 4 - p.x, dz = cz + 3 - p.z, d = Math.hypot(dx, dz);
      if (d > 1.5) { p.x += dx / d * 1.6 * dt; p.z += dz / d * 1.6 * dt; face(patou.m, dx, dz); patou.m.position.y = 0; }
      patou.m.userData.tail.rotation.y = Math.sin(time * 6) * 0.4;
      patou.m.userData.head.rotation.y = Math.sin(time * 0.7) * 0.5;
    }

    // Marmottes : elles se cachent quand on approche.
    for (const mm of marmots) {
      mm.timer -= dt;
      const near = Math.hypot(mm.m.position.x - me.x, mm.m.position.z) < 6 && me.y < 3;
      if (near) mm.up = false;
      else if (mm.timer <= 0) { mm.up = !mm.up; mm.timer = rand(3, 9); }
      mm.m.position.y += ((mm.up ? 0 : -0.75) - mm.m.position.y) * Math.min(1, dt * (mm.up ? 2 : 8));
      mm.m.rotation.y = Math.sin(time * 0.5 + mm.timer) * 0.6;
    }

    // Vautours
    for (const v of vultures) {
      v.a += v.sp * dt;
      const x = v.cx + Math.cos(v.a) * v.r, z = v.cz + Math.sin(v.a) * v.r * 0.5;
      const y = me.y + v.dy + Math.sin(v.a * 2) * 1.5;
      v.m.position.lerp(new THREE.Vector3(x, y, z), Math.min(1, dt * 2));
      face(v.m, -Math.sin(v.a) * Math.sign(v.sp), Math.cos(v.a) * 0.5 * Math.sign(v.sp));
      v.m.userData.roll.rotation.x = -0.35 * Math.sign(v.sp);
      for (const [w, s] of v.m.userData.wings) w.rotation.x = s * (0.12 + Math.sin(time * 1.3 + v.a) * 0.05);
    }

    // Chocards
    flock.timer -= dt;
    if (flock.timer <= 0) { flock.timer = rand(4, 10); flock.tx = rand(-18, 18); flock.ty = me.y + rand(-2, 10); }
    flock.x += (flock.tx - flock.x) * Math.min(1, dt * 0.6);
    flock.y += (flock.ty - flock.y) * Math.min(1, dt * 0.6);
    for (const c of choughs) {
      c.ph += dt * 3;
      c.m.position.set(flock.x + c.ox + Math.sin(c.ph) * 1.2, flock.y + c.oy + Math.sin(c.ph * 1.7) * 0.6, flock.z + c.oz + Math.cos(c.ph) * 1.2);
      face(c.m, flock.tx - flock.x + Math.cos(c.ph), Math.sin(c.ph));
      for (const [w, s] of c.m.userData.wings) w.rotation.x = s * Math.sin(time * 22 + c.ph) * 0.8;
    }

    // Gypaète
    if (gypFlight) {
      const f = gypFlight; f.t += dt / 12;
      if (f.t >= 1) { gyp.visible = false; gypFlight = null; }
      else {
        gyp.position.set(f.dir * (-45 + 90 * f.t), me.y + 6 + Math.sin(f.t * 9) * 1.2, -4 + Math.sin(f.t * 3) * 2);
        face(gyp, f.dir, 0);
        gyp.userData.roll.rotation.x = Math.sin(f.t * 9) * 0.15;
        for (const [w, s] of gyp.userData.wings) w.rotation.x = s * (0.08 + Math.sin(time * 1.1) * 0.06);
      }
    }
  }

  return {
    update,
    reset() {
      for (const a of isards) { a.idx = -1; a.leap = null; a.queue = []; }
      for (const d of dahuts) d.idx = -1;
    },
    gypaete(dir) { gypFlight = { dir, t: 0 }; gyp.visible = true; },
    // Un isard passe près du joueur, quatre à six corniches par bond.
    superLeap(meIdx) {
      let a = isards[0], best = Infinity;
      for (const s of isards) { const d = Math.abs(s.idx - meIdx); if (d < best && !s.leap) { best = d; a = s; } }
      a.queue = [];
      let i = clamp(meIdx, 1, N() - 2);
      for (let k = 0; k < 6; k++) { i = clamp(i + 4 + Math.floor(Math.random() * 3), 1, N() - 2); a.queue.push(i); }
      a.wait = 0;
    },
  };
}
