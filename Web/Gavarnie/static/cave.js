// La grotte de Casteret, sous le fond du cirque (2e challenge). L'entrée (le trou dans la
// prairie, le lichen) est un décor visible de tous ; l'intérieur (boyaux, salle) n'est construit
// que pour les grimpeurs venus pour la grotte (rectangles reçus au welcome, jamais dans map.json).
// Le jeu reste dans le plan z = 0 : la roche est en coupe, le grimpeur se voit dans ses vides.
import { THREE, S, roughen, mat, mulberry32, textSprite } from "./util.js";

export function createCave(world, map) {
  const { scene, X3, Y3 } = world;
  const F = map.platforms[0].y;
  const mouth = map.cave_mouth;
  const rng = mulberry32(0xca57e2e7);

  // ─────────────── l'entrée, dans la prairie : la bouche du puits ───────────────
  const hole = mouth.hole;
  const hx = X3(hole.x + hole.w / 2);
  // Le trou : étroit dans le plan du jeu (14 px), plus long en profondeur, bord noir dégradé.
  const pit = new THREE.Mesh(new THREE.CircleGeometry(0.5, 24), new THREE.MeshBasicMaterial({ color: 0x030303 }));
  pit.rotation.x = -Math.PI / 2; pit.scale.set((hole.w * S + 0.05) / 1, 1.5, 1); pit.position.set(hx, 0.02, 0);
  const lip = new THREE.Mesh(new THREE.RingGeometry(0.5, 0.75, 24), new THREE.MeshBasicMaterial({ color: 0x2a2219, transparent: true, opacity: 0.8 }));
  lip.rotation.x = -Math.PI / 2; lip.scale.copy(pit.scale); lip.position.set(hx, 0.021, 0);
  scene.add(pit, lip);
  // La margelle : des pierres en ellipse autour de la bouche, jamais sur la ligne où l'on
  // marche (|z| petit), toutes couvertes de lichen jaune-vert.
  const lichenMat = mat(0xb5c24a, { roughness: 1 }), lichenMat2 = mat(0x8da13a, { roughness: 1 });
  const tuft = (x, y, z, r) => {
    const t = new THREE.Mesh(new THREE.IcosahedronGeometry(r, 0), rng() < 0.5 ? lichenMat : lichenMat2);
    t.position.set(x, y, z); t.scale.y = 0.5;
    scene.add(t);
  };
  for (let k = 0; k < 22; k++) {
    const a = (k / 22) * Math.PI * 2;
    const z = Math.cos(a) * 1.25;
    if (Math.abs(z) < 0.45) continue;
    const x = hx + Math.sin(a) * 1.1, r = 0.2 + rng() * 0.16;
    const st = new THREE.Mesh(roughen(new THREE.IcosahedronGeometry(r, 0), r * 0.25, 4000 + k), mat(rng() < 0.5 ? 0x6f675e : 0x847b70));
    st.position.set(x, r * 0.5, z); st.scale.y = 0.7; st.castShadow = st.receiveShadow = true;
    scene.add(st);
    for (let j = 0; j < 2; j++) tuft(x + (rng() - 0.5) * r, r * 0.8, z + (rng() - 0.5) * r, 0.06 + rng() * 0.07);
  }
  // Du lichen au sol tout autour de la bouche, et sur un gros bloc derrière le puits.
  for (let k = 0; k < 30; k++) {
    const a = rng() * Math.PI * 2, d = 0.5 + rng() * 1.2;
    tuft(hx + Math.sin(a) * d * 1.1, 0.03, Math.cos(a) * d * 1.3, 0.05 + rng() * 0.08);
  }
  const boulder = new THREE.Mesh(roughen(new THREE.IcosahedronGeometry(1.3, 1), 0.25, 4100), mat(0x7a7268));
  boulder.position.set(hx - 0.6, 0.7, -2.6); boulder.scale.set(1.2, 0.8, 0.9); boulder.castShadow = boulder.receiveShadow = true;
  scene.add(boulder);
  for (let k = 0; k < 14; k++) tuft(hx - 0.6 + (rng() - 0.5) * 2.4, 0.5 + rng() * 1.1, -1.9 + rng() * 0.2, 0.07 + rng() * 0.12);

  // Sous la prairie : un plafond noir vu d'en dessous (invisible d'en haut, face vers le bas).
  const under = new THREE.Mesh(new THREE.PlaneGeometry(160, 160), new THREE.MeshBasicMaterial({ color: 0x050505 }));
  under.rotation.x = Math.PI / 2; under.position.y = -0.04;
  scene.add(under);

  let interior = null;

  // ─────────────── l'intérieur ───────────────
  function setInterior(info) {
    if (interior || !info) return;
    interior = new THREE.Group();
    const rects = info.rects, bottom = info.bottom + 400;
    // La roche = la boîte de la grotte moins les vides, découpée en bandes horizontales.
    const ys = new Set([F, bottom]);
    for (const r of rects) { ys.add(r[1]); ys.add(r[3]); }
    const bands = [...ys].sort((a, b) => a - b);
    const rock = mat(0x6b5d50), rock2 = mat(0x5e5246);
    for (let i = 0; i < bands.length - 1; i++) {
      const y0 = bands[i], y1 = bands[i + 1], mid = (y0 + y1) / 2;
      const open = rects.filter((r) => r[1] <= mid && r[3] >= mid).map((r) => [r[0], r[2]]).sort((a, b) => a[0] - b[0]);
      let x = -200;
      const solids = [];
      for (const [a, b] of open) { if (a > x) solids.push([x, a]); x = Math.max(x, b); }
      if (x < map.width + 200) solids.push([x, map.width + 200]);
      for (const [a, b] of solids) {
        const top = Math.min(Y3(y0), -0.03), bot = Y3(y1);
        const h = top - bot;
        if (h <= 0) continue;
        const g = new THREE.BoxGeometry((b - a) * S, h, 4, Math.max(1, Math.round((b - a) * S / 1.5)), Math.max(1, Math.round(h / 1.5)), 2);
        const m = new THREE.Mesh(roughen(g, 0.06, i * 31 + Math.round(a)), (i + Math.round(a / 100)) % 2 ? rock : rock2);
        m.position.set(X3((a + b) / 2), (top + bot) / 2, -1);
        m.receiveShadow = true;
        interior.add(m);
      }
    }
    // Le fond des boyaux, derrière le grimpeur.
    const back = new THREE.Mesh(new THREE.PlaneGeometry(map.width * S + 20, (bottom - F) * S), mat(0x3a3029));
    back.position.set(0, Y3((F + bottom) / 2), -1.1);
    interior.add(back);

    // La salle : stalactites, la corde (remonter), la paroi de glace et son registre (le flag).
    const [cx0, cy0, cx1, cy1] = info.chamber;
    const stal = mat(0x8c8070);
    for (let k = 0; k < 28; k++) {
      const h = 0.4 + rng() * 1.6;
      const c = new THREE.Mesh(new THREE.ConeGeometry(0.12 + rng() * 0.18, h, 6), stal);
      c.rotation.x = Math.PI;
      c.position.set(X3(cx0 + 20 + rng() * (cx1 - cx0 - 40)), Y3(cy0) - h / 2, -0.4 - rng() * 0.6);
      interior.add(c);
      if (rng() < 0.4) {   // stalagmite en face
        const m2 = new THREE.Mesh(new THREE.ConeGeometry(0.15 + rng() * 0.15, h * 0.6, 6), stal);
        m2.position.set(c.position.x, Y3(cy1) + h * 0.3, -0.7 - rng() * 0.3);
        interior.add(m2);
      }
    }
    const ropeX = X3(info.rope.x);
    const ropeMesh = new THREE.Mesh(new THREE.CylinderGeometry(0.04, 0.04, (cy1 - cy0) * S, 6), mat(0xc9a86a));
    ropeMesh.position.set(ropeX, Y3((cy0 + cy1) / 2), -0.3);
    interior.add(ropeMesh);
    // La glace de Casteret : une coulée gelée translucide contre la paroi du fond.
    const ice = mat(0xbfe6ff, { roughness: 0.15, metalness: 0.1, transparent: true, opacity: 0.75 });
    const gw = 36, gx0 = info.book.x - gw / 2, gh = 180 * S;
    const wall = new THREE.Mesh(new THREE.BoxGeometry(gw * S, gh, 0.5), ice);
    wall.position.set(X3(gx0 + gw / 2), Y3(cy1) + gh / 2, -0.6);
    interior.add(wall);
    for (let k = 0; k < 5; k++) {   // quelques colonnes de glace devant
      const h = gh * (0.4 + rng() * 0.5);
      const col = new THREE.Mesh(new THREE.CylinderGeometry(0.08 + rng() * 0.08, 0.15 + rng() * 0.1, h, 7), ice);
      col.position.set(X3(gx0 + rng() * gw), Y3(cy1) + h / 2, -0.25);
      interior.add(col);
    }
    // Le registre, posé dans une niche de la glace (une boîte de fer, comme celle du cairn).
    const bookBox = new THREE.Mesh(new THREE.BoxGeometry(0.5, 0.35, 0.35), mat(0x4a4038, { roughness: 0.6, metalness: 0.5 }));
    bookBox.position.set(X3(info.book.x), Y3(cy1) + 0.18, 0);
    interior.add(bookBox);
    const sign = textSprite("Salle Casteret", { bg: "rgba(60,40,20,.85)" });
    sign.scale.multiplyScalar(0.7);
    sign.position.set(X3((cx0 + cx1) / 2), Y3(cy0) - 2.2, -0.6);
    interior.add(sign);
    // Quelques lueurs (vers luisants, gouttes) pour qu'on ne soit pas dans le noir complet.
    const glow = new THREE.PointLight(0x7fb3ff, 1.2, 14, 1.5);
    glow.position.set(X3(gx0), Y3(cy1) + 4, 1);
    interior.add(glow);
    scene.add(interior);
  }

  return { setInterior, floorY: F };
}
