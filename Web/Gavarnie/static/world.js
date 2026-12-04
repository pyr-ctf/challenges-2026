// Le cirque : relief, corniches, décor, ciel (jour/nuit, orage, mer de nuages).
import { THREE, S, hash, noise2, roughen, mat, mulberry32, clamp, smooth, makePoints, dotTexture, textSprite, boardTexture } from "./util.js";

const R = 27;                     // rayon du cirque
const DAY = 12 * 60;              // un cycle jour/nuit, en secondes (horloge du serveur)

export function createWorld(map) {
  const floorPy = map.platforms[0].y;
  const X3 = (px) => (px - map.width / 2) * S;
  const Y3 = (py) => (floorPy - py) * S;
  const topY = Y3(map.exit_y);              // la brèche
  const rimY = topY + 14;                   // crête du cirque
  const climbTopY = Y3(map.climb.top);
  const prog = (y3) => clamp(y3 / climbTopY, 0, 1);
  const cloudLo = 0.40 * climbTopY, cloudHi = 0.50 * climbTopY;   // la mer de nuages
  const rng = mulberry32(0x6a7a);
  const animated = [];                      // textures d'eau à faire défiler

  const scene = new THREE.Scene();
  scene.fog = new THREE.Fog(0xa9c6db, 35, 230);
  scene.background = new THREE.Color(0xa9c6db);
  const camera = new THREE.PerspectiveCamera(50, innerWidth / innerHeight, 0.1, 900);

  const hemi = new THREE.HemisphereLight(0xdbe9f5, 0x55503f, 1.1);
  const sun = new THREE.DirectionalLight(0xfff1dc, 2.2);
  sun.castShadow = true;
  sun.shadow.mapSize.set(2048, 2048);
  Object.assign(sun.shadow.camera, { left: -26, right: 26, top: 18, bottom: -18, near: 1, far: 140 });
  sun.shadow.bias = -0.0005;
  // La frontale du grimpeur, allumée la nuit et dans l'orage.
  const headlamp = new THREE.PointLight(0xffe2b0, 0, 16, 1.2);
  scene.add(hemi, sun, sun.target, headlamp);

  // ─────────────── le fond du cirque ───────────────
  const ground = new THREE.Mesh(new THREE.CircleGeometry(70, 48),
    new THREE.MeshStandardMaterial({ color: 0x5f7d3c, roughness: 1 }));
  ground.rotation.x = -Math.PI / 2; ground.receiveShadow = true;
  scene.add(ground);

  // Le gave, de la Grande Cascade vers le village, et son petit pont.
  const gavePts = [[0, -24], [2.5, -16], [-3, -8], [1, 0], [6, 10], [4, 22], [9, 40]]
    .map(([x, z]) => new THREE.Vector3(x, 0.04, z));
  const gaveCurve = new THREE.CatmullRomCurve3(gavePts);
  {
    const N = 120, pos = [], uv = [], idx = [];
    for (let i = 0; i <= N; i++) {
      const t = i / N, p = gaveCurve.getPoint(t), d = gaveCurve.getTangent(t);
      const nx = -d.z, nz = d.x, w = 0.8 + t * 0.7;
      pos.push(p.x + nx * w, 0.04, p.z + nz * w, p.x - nx * w, 0.04, p.z - nz * w);
      uv.push(0, t * 30, 1, t * 30);
      if (i < N) idx.push(i * 2, i * 2 + 1, i * 2 + 2, i * 2 + 1, i * 2 + 3, i * 2 + 2);
    }
    const geo = new THREE.BufferGeometry();
    geo.setAttribute("position", new THREE.Float32BufferAttribute(pos, 3));
    geo.setAttribute("uv", new THREE.Float32BufferAttribute(uv, 2));
    geo.setIndex(idx); geo.computeVertexNormals();
    const tex = waterTexture(true);
    animated.push([tex, 0.8]);
    const gave = new THREE.Mesh(geo, new THREE.MeshStandardMaterial({
      color: 0x7fb6d6, map: tex, roughness: 0.15, metalness: 0.1, transparent: true, opacity: 0.9 }));
    gave.receiveShadow = true;
    scene.add(gave);
    // Le pont, là où le gave croise le sentier (le plan du jeu, z = 0).
    let tb = 0;
    for (let i = 0; i <= 200; i++) if (Math.abs(gaveCurve.getPoint(i / 200).z) < Math.abs(gaveCurve.getPoint(tb).z)) tb = i / 200;
    const bp = gaveCurve.getPoint(tb);
    const bridge = new THREE.Group();
    const wood = mat(0x7a5233), dark = mat(0x4e3420);
    for (let k = -6; k <= 6; k++) {
      const plank = new THREE.Mesh(new THREE.BoxGeometry(0.22, 0.08, 1.4), k % 2 ? wood : dark);
      plank.position.set(k * 0.24, 0.12, 0); plank.receiveShadow = true;
      bridge.add(plank);
    }
    for (const z of [-0.7, 0.7]) {
      const rail = new THREE.Mesh(new THREE.BoxGeometry(3.2, 0.07, 0.07), dark);
      rail.position.set(0, 0.7, z); bridge.add(rail);
      for (const x of [-1.5, 0, 1.5]) {
        const post = new THREE.Mesh(new THREE.BoxGeometry(0.09, 0.7, 0.09), dark);
        post.position.set(x, 0.38, z); post.castShadow = true; bridge.add(post);
      }
    }
    bridge.position.set(bp.x, 0, 0.6);
    scene.add(bridge);
  }

  // L'hôtellerie du Cirque, au pied des parois.
  {
    const h = new THREE.Group();
    const stone = mat(0xd2c8b6), slate = mat(0x474c55), wood = mat(0x6b4a2d), glass = mat(0x2c3a46, { roughness: 0.3 });
    const body = new THREE.Mesh(new THREE.BoxGeometry(7, 3.4, 4.4), stone);
    body.position.y = 1.7; body.castShadow = body.receiveShadow = true; h.add(body);
    for (const s of [-1, 1]) {
      const roof = new THREE.Mesh(new THREE.BoxGeometry(7.6, 0.18, 2.9), slate);
      roof.position.set(0, 4.15, s * 1.1); roof.rotation.x = s * 0.62; roof.castShadow = true; h.add(roof);
    }
    const chimney = new THREE.Mesh(new THREE.BoxGeometry(0.6, 1.4, 0.6), stone);
    chimney.position.set(2.2, 4.6, -0.6); h.add(chimney);
    for (const x of [-2.4, -0.8, 0.8, 2.4]) for (const y of [1.2, 2.6]) {
      if (x === 0.8 && y === 1.2) continue;
      const win = new THREE.Mesh(new THREE.BoxGeometry(0.7, 0.8, 0.05), glass);
      win.position.set(x, y, 2.22); h.add(win);
      for (const s of [-1, 1]) {
        const shutter = new THREE.Mesh(new THREE.BoxGeometry(0.36, 0.84, 0.05), mat(0x8c2f2a));
        shutter.position.set(x + s * 0.55, y, 2.24); h.add(shutter);
      }
    }
    const door = new THREE.Mesh(new THREE.BoxGeometry(0.9, 1.6, 0.06), wood);
    door.position.set(0.8, 0.8, 2.22); h.add(door);
    const sign = new THREE.Mesh(new THREE.PlaneGeometry(3.2, 0.6),
      new THREE.MeshStandardMaterial({ map: boardTexture(["Hôtellerie du Cirque"], { h: 96 }), roughness: 0.9 }));
    sign.position.set(0, 3.25, 2.24); h.add(sign);
    const bench = new THREE.Mesh(new THREE.BoxGeometry(2, 0.12, 0.5), wood);
    bench.position.set(-1.8, 0.5, 2.9); h.add(bench);
    h.position.set(-15, 0, -11); h.rotation.y = 0.35;
    scene.add(h);
    // La fumée de la cheminée.
    const smoke = makePoints(40, 0xdddddd, 0.9, 0.35, () => [0, 0, 0]);
    smoke.userData.origin = new THREE.Vector3();
    smoke.userData.h = Float32Array.from({ length: 40 }, (_, i) => (i / 40) * 6);   // étalée dès le départ
    h.updateMatrixWorld(); smoke.userData.origin.setFromMatrixPosition(chimney.matrixWorld).add(new THREE.Vector3(0, 0.8, 0));
    scene.add(smoke);
    animated.push([null, 0, smoke]);
  }

  // Le panneau publicitaire de l'événement, au fond de la prairie.
  {
    const g = new THREE.Group(), wood = mat(0x5a3d25), dark = mat(0x3b2716);
    for (const x of [-1.9, 1.9]) {
      const post = new THREE.Mesh(new THREE.BoxGeometry(0.28, 3.2, 0.28), wood);
      post.position.set(x, 1.6, 0); post.castShadow = true; g.add(post);
    }
    const frame = new THREE.Mesh(new THREE.BoxGeometry(4.9, 4.9, 0.22), dark);
    frame.position.set(0, 3.65, -0.05); frame.castShadow = true; g.add(frame);
    const tex = new THREE.TextureLoader().load("/static/pyrctf.png");
    tex.colorSpace = THREE.SRGBColorSpace;
    const face = new THREE.Mesh(new THREE.PlaneGeometry(4.5, 4.5),
      new THREE.MeshStandardMaterial({ map: tex, emissive: 0xffffff, emissiveMap: tex, emissiveIntensity: 0.55, roughness: 0.8 }));
    face.position.set(0, 3.65, 0.075); g.add(face);
    const roof = new THREE.Mesh(new THREE.BoxGeometry(5.3, 0.16, 0.7), dark);
    roof.position.set(0, 6.22, 0.15); g.add(roof);
    g.position.set(-7, 0, -8.5); g.rotation.y = 0.3;
    scene.add(g);
  }

  // Le poteau indicateur au départ.
  {
    const post = new THREE.Mesh(new THREE.CylinderGeometry(0.07, 0.08, 2.6), mat(0x6b4a2d));
    post.position.set(-3.2, 1.3, -1.6); post.castShadow = true;
    const b1 = new THREE.Mesh(new THREE.PlaneGeometry(2.8, 0.55), new THREE.MeshStandardMaterial({
      map: boardTexture([`Brèche de Roland  ${map.altitude.top} m  ↑`], { w: 1024, h: 200, bg: "#c9a227", fg: "#2a2015" }), side: THREE.DoubleSide }));
    b1.position.set(-3.2 + 1.4 + 0.06, 2.3, -1.5);     // part à droite du poteau
    const b2 = new THREE.Mesh(new THREE.PlaneGeometry(2.2, 0.5), new THREE.MeshStandardMaterial({
      map: boardTexture(["Gavarnie village  ↓"], { w: 1024, h: 233, bg: "#c9a227", fg: "#2a2015" }), side: THREE.DoubleSide }));
    b2.position.set(-3.2 - 1.1 - 0.06, 1.8, -1.5);    // part à gauche
    scene.add(post, b1, b2);
  }

  // Blocs éboulés, pins, fleurs.
  for (let i = 0; i < 34; i++) {
    const r = 0.4 + rng() * 1.6;
    const b = new THREE.Mesh(roughen(new THREE.IcosahedronGeometry(r, 1), r * 0.25, i), mat(rng() < 0.5 ? 0x7d746a : 0x8a8278));
    b.position.set((rng() - 0.5) * 52, r * 0.4, -3 - rng() * 18);
    b.castShadow = b.receiveShadow = true;
    scene.add(b);
  }
  const pine = mat(0x2f4a2a), pine2 = mat(0x3a5a32), trunk = mat(0x4a3626);
  const pineGeo = [1, 2, 3].map((k) => new THREE.ConeGeometry(1 - k * 0.22, 1.3, 7));
  for (let i = 0; i < 60; i++) {
    const s = 0.8 + rng() * 1.4, side = rng() < 0.5 ? -1 : 1;
    const g = new THREE.Group();
    pineGeo.forEach((geo, k) => {
      const c = new THREE.Mesh(geo, k % 2 ? pine2 : pine);
      c.position.y = 0.9 + k * 0.75; c.castShadow = true; g.add(c);
    });
    const t = new THREE.Mesh(new THREE.CylinderGeometry(0.1, 0.13, 0.9), trunk);
    t.position.y = 0.45; g.add(t);
    g.scale.setScalar(s);
    g.position.set(side * (7 + rng() * 18), 0, -2 - rng() * 20);
    if (Math.hypot(g.position.x, g.position.z) < R - 3) scene.add(g);
  }
  const flowerCols = [0xffd54a, 0x5b6fd8, 0xffffff, 0xd85b9c, 0x3f62c9];
  const flowerPos = [], flowerCol = [];
  const addFlower = (x, y, z) => {
    const c = new THREE.Color(flowerCols[Math.floor(rng() * flowerCols.length)]);
    flowerPos.push(x, y, z); flowerCol.push(c.r, c.g, c.b);
  };
  for (let i = 0; i < 700; i++) addFlower((rng() - 0.5) * 50, 0.08, -1 - rng() * 22 + (rng() < 0.3 ? 12 : 0));

  // ─────────────── les parois ───────────────
  // Des tranches de demi-cylindre (un peu plus), vues de l'intérieur, que le moteur peut
  // écarter quand elles sont hors champ. Le relief dépend de (angle, altitude) : les
  // tranches se raccordent sans fissure.
  const wallMat = new THREE.MeshStandardMaterial({ vertexColors: true, roughness: 0.95, flatShading: true, side: THREE.BackSide });
  const nChunks = Math.ceil((rimY + 6) / 60), CH = (rimY + 6) / nChunks;
  const rockA = new THREE.Color(0x8d847a), rockB = new THREE.Color(0x5e564f), moss = new THREE.Color(0x5d6b45);
  const snowC = new THREE.Color(0xf3f6f8), iceC = new THREE.Color(0xcfe6f5), c = new THREE.Color();
  for (let k = 0; k < nChunks; k++) {
    const y0 = -6 + k * CH;
    const geo = new THREE.CylinderGeometry(R, R, CH, 120, Math.round(CH / 2.2), true, Math.PI * 0.28, Math.PI * 1.44);
    const pos = geo.attributes.position, colors = [];
    for (let i = 0; i < pos.count; i++) {
      const x = pos.getX(i), ly = pos.getY(i), z = pos.getZ(i);
      const wy = Math.round((y0 + CH / 2 + ly) * 1000) / 1000;
      const ang = Math.atan2(x, z), r = Math.hypot(x, z);
      const big = noise2(ang * 4, wy * 0.04), fine = hash(Math.round(ang * 400), Math.round(wy * 10), 7);
      // Les gradins de Gavarnie : de grandes vires horizontales.
      const strata = Math.max(0, Math.sin(wy * 0.11 + Math.sin(ang * 2) * 0.8 + big)) * 2.4;
      const nr = r - strata - big * 1.6 - fine * 0.35;
      pos.setXYZ(i, (x / r) * nr, ly, (z / r) * nr);
      const t = prog(wy);
      c.copy(rockA).lerp(rockB, 0.5 + 0.5 * Math.sin(wy * 0.9 + big * 2));
      if (t < 0.25 && strata > 1.6) c.lerp(moss, 0.7 * (1 - t / 0.25));
      if (wy > rimY - 9 + big * 3) c.lerp(snowC, 0.9);
      else if (t > 0.55 && strata > 2.3 - t) c.lerp(snowC, 0.4 + 0.4 * t);
      if (t > 0.8 && noise2(ang * 6 + 9, wy * 0.05) > 0.25) c.lerp(iceC, 0.8);   // le glacier
      colors.push(c.r, c.g, c.b);
    }
    geo.setAttribute("color", new THREE.Float32BufferAttribute(colors, 3));
    geo.computeVertexNormals();
    const wall = new THREE.Mesh(geo, wallMat);
    wall.position.y = y0 + CH / 2;
    wall.receiveShadow = true;
    scene.add(wall);
  }

  // ─────────────── les cascades ───────────────
  const cascade = (ang, y0, h, w, mist) => {
    const tex = waterTexture();
    tex.repeat.set(1, h / 14);
    animated.push([tex, 1.6 + rng() * 0.6]);
    const plane = new THREE.Mesh(new THREE.PlaneGeometry(w, h),
      new THREE.MeshBasicMaterial({ map: tex, transparent: true, opacity: 0.85, depthWrite: false }));
    const rr = R - 2.8;
    plane.position.set(Math.sin(ang) * rr, y0 + h / 2, Math.cos(ang) * rr);
    plane.rotation.y = ang + Math.PI;
    scene.add(plane);
    if (mist) {
      const m = makePoints(160, 0xffffff, 1.2, 0.3, () => [(Math.random() - 0.5) * 5, Math.random() * 4, (Math.random() - 0.5) * 3]);
      m.position.set(Math.sin(ang) * (rr - 1.5), y0, Math.cos(ang) * (rr - 1.5));
      m.userData.mist = true;
      scene.add(m);
      animated.push([null, 0, m]);
    }
  };
  cascade(Math.PI, 0, climbTopY * 0.2, 2.8, true);                   // la Grande Cascade
  for (let i = 0; i < 14; i++) {
    const ang = Math.PI + (rng() < 0.5 ? -1 : 1) * (0.25 + rng() * 0.6);
    cascade(ang, rng() * climbTopY * 0.9, 30 + rng() * 110, 0.6 + rng(), false);
  }

  // ─────────────── les corniches ───────────────
  // Reconstruites à chaque remodelage du cirque (nouvelle carte), d'où buildPlatforms().
  const capMat = {
    grass: mat(0x6d8f42), rock: mat(0x9a9187), snow: mat(0xeef3f6, { roughness: 0.8 }),
    ice: new THREE.MeshStandardMaterial({ color: 0xbfe6ff, roughness: 0.08, metalness: 0.2, emissive: 0x16303f, flatShading: true }),
    crumble: mat(0xa08066),
    moving: mat(0xd9dee2, { roughness: 0.6 }),
  };
  const icicleGeo = new THREE.ConeGeometry(0.08, 0.6, 5); icicleGeo.rotateX(Math.PI);
  const icicleMat = new THREE.MeshStandardMaterial({ color: 0xdff3ff, roughness: 0.1, transparent: true, opacity: 0.85 });
  const crackMat = mat(0x2b241f);
  const plats3d = [], platGroups = [];
  let platRoot = null;

  function hut() {   // un petit refuge de pierre, toit de lauzes
    const h = new THREE.Group();
    const walls = new THREE.Mesh(new THREE.BoxGeometry(3, 1.8, 2), mat(0xc4b9a6));
    walls.position.y = 0.9; walls.castShadow = walls.receiveShadow = true;
    h.add(walls);
    for (const sd of [-1, 1]) {
      const roof = new THREE.Mesh(new THREE.BoxGeometry(3.4, 0.14, 1.35), mat(0x474c55));
      roof.position.set(0, 2.15, sd * 0.5); roof.rotation.x = sd * 0.62; roof.castShadow = true;
      h.add(roof);
    }
    const door = new THREE.Mesh(new THREE.BoxGeometry(0.6, 1.1, 0.05), mat(0x8c2f2a));
    door.position.set(-0.7, 0.55, 1.01);
    const win = new THREE.Mesh(new THREE.BoxGeometry(0.5, 0.45, 0.05), mat(0xffd98a, { emissive: 0x6b4a10 }));
    win.position.set(0.6, 1.0, 1.01);
    const chimney = new THREE.Mesh(new THREE.BoxGeometry(0.35, 0.8, 0.35), mat(0xc4b9a6));
    chimney.position.set(0.9, 2.4, -0.3);
    h.add(door, win, chimney);
    return h;
  }

  // Le grand cairn de la brèche : des pierres plates empilées, de plus en plus petites, et
  // au sommet la boîte métallique du registre (comme sur les sommets pyrénéens).
  function cairn() {
    const g = new THREE.Group(), crng = mulberry32(0xca1e);
    let y = 0;
    for (let k = 0; k < 17; k++) {
      const t = k / 16, r = 1.9 - 1.5 * t + crng() * 0.15;
      const st = new THREE.Mesh(roughen(new THREE.IcosahedronGeometry(r, 1), r * 0.12, 700 + k),
        mat([0x8a8178, 0x7a7168, 0x968c81, 0x6d665f][k % 4]));
      const h = 0.3 + crng() * 0.08;
      st.scale.set(1, h / r, 0.85 + crng() * 0.25);
      st.rotation.y = crng() * Math.PI;
      st.position.set((crng() - 0.5) * 0.18 * (1 - t), y + h * 0.5, (crng() - 0.5) * 0.18);
      st.castShadow = st.receiveShadow = true;
      g.add(st);
      y += h * 0.78;
    }
    const box = new THREE.Group();
    const metal = new THREE.MeshStandardMaterial({ color: 0x5f6b62, roughness: 0.45, metalness: 0.7 });
    const body = new THREE.Mesh(new THREE.BoxGeometry(0.55, 0.38, 0.4), metal);
    const lid = new THREE.Mesh(new THREE.BoxGeometry(0.6, 0.06, 0.45), metal);
    lid.position.y = 0.22;
    const plate = new THREE.Mesh(new THREE.BoxGeometry(0.3, 0.12, 0.01), new THREE.MeshStandardMaterial({ color: 0xd8c27a, metalness: 0.8, roughness: 0.3 }));
    plate.position.set(0, 0.02, 0.205);
    box.add(body, lid, plate);
    box.position.y = y + 0.18;
    box.rotation.y = 0.15;
    g.add(box);
    g.position.set(-3.5, 0, -2.2);
    return g;
  }

  function board(p, width = 2.2) {
    const alt = Math.round(map.altitude.bottom + (floorPy - p.y) / (floorPy - map.exit_y) * (map.altitude.top - map.altitude.bottom));
    const g = new THREE.Group();
    const b = new THREE.Mesh(new THREE.PlaneGeometry(width, width * 0.31),
      new THREE.MeshStandardMaterial({ map: boardTexture([p.name, `${alt} m`]), roughness: 0.9 }));
    b.position.y = 1.35;
    const leg = new THREE.Mesh(new THREE.BoxGeometry(0.1, 1.2, 0.1), mat(0x5a3d25));
    leg.position.set(0, 0.6, -0.06);
    g.add(b, leg);
    return g;
  }

  function buildPlatforms(m) {
    if (platRoot) {
      scene.remove(platRoot);
      platRoot.traverse((o) => { o.geometry?.dispose(); if (o.material?.map) o.material.map.dispose(); });
    }
    platRoot = new THREE.Group();
    plats3d.length = 0; platGroups.length = 0;
    const fPos = [], fCol = [];
    const frng = mulberry32(m.seed || 1);
    for (const [i, p] of m.platforms.entries()) {
      const w = p.w * S, top = Y3(p.y), x = X3(p.x + p.w / 2), t = prog(top);
      plats3d.push({ x, top, w, kind: p.kind });
      if (p.kind === "floor") { platGroups.push(null); continue; }
      const g = new THREE.Group();
      g.position.set(x, top, 0);
      if (p.kind === "exit") {
        const shelf = new THREE.Mesh(roughen(new THREE.BoxGeometry(w + 6, 3, 10, 12, 2, 4), 0.35, i, 1.5), mat(0x857b70));
        shelf.position.set(0, -1.5, -3); shelf.receiveShadow = true;
        const cap = new THREE.Mesh(new THREE.BoxGeometry(w + 6, 0.25, 10), capMat.snow);
        cap.position.set(0, 0.1, -3); cap.receiveShadow = true;
        g.add(shelf, cap);
        for (const side of [-1, 1]) {   // les deux tours de part et d'autre de la brèche
          const tower = new THREE.Mesh(roughen(new THREE.BoxGeometry(7, 16, 7, 3, 6, 3), 0.7, 50 + side), mat(0x7b7168));
          tower.position.set(side * 15.5, 8, -5); tower.castShadow = tower.receiveShadow = true;
          g.add(tower);
        }
        // Éboulis et plaques de neige sur le replat.
        const drng = mulberry32(0xb2ec4e);
        for (let k = 0; k < 26; k++) {
          const r = 0.25 + drng() * 0.7;
          const st = new THREE.Mesh(roughen(new THREE.IcosahedronGeometry(r, 0), r * 0.3, 900 + k), mat(drng() < 0.5 ? 0x7d746a : 0x8f877d));
          st.scale.y = 0.55;
          st.position.set((drng() - 0.5) * (w + 4), 0.15, -1.5 - drng() * 6.5);
          st.castShadow = st.receiveShadow = true;
          g.add(st);
        }
        g.add(cairn());
        const label = textSprite("Brèche de Roland", { size: 30, color: "#1f2a33", bg: "rgba(255,255,255,.75)" });
        label.position.set(0, 6.4, -3); label.scale.multiplyScalar(1.4);
        g.add(label);
        platRoot.add(g); platGroups.push(g);
        continue;
      }
      const big = p.kind === "refuge" || p.kind === "plateau";
      const depth = big ? 4.2 : 2.6, dz = big ? -0.8 : 0;
      const rockCol = p.kind === "crumble" ? 0x8f6f5a : (t > 0.8 ? 0x7f7a78 : [0x8b8178, 0x857d74, 0x918679][i % 3]);
      const rock = new THREE.Mesh(
        roughen(new THREE.BoxGeometry(w, big ? 1.6 : 0.9, depth, Math.max(2, Math.round(w)), 2, 3), big ? 0.25 : 0.16, i, big ? 0.8 : 0.45),
        mat(rockCol));
      rock.position.set(0, big ? -0.8 : -0.45, dz);
      rock.castShadow = rock.receiveShadow = true;
      let capKind = t < 0.14 ? "grass" : t < 0.38 ? (i % 3 ? "grass" : "rock") : t < 0.58 ? (i % 4 ? "rock" : "grass") : "snow";
      if (p.kind === "ice" || p.kind === "crumble" || p.kind === "moving") capKind = p.kind;
      const cap = new THREE.Mesh(new THREE.BoxGeometry(w + 0.05, 0.12, depth + 0.05), capMat[capKind]);
      cap.position.set(0, 0.02, dz); cap.receiveShadow = true;
      g.add(rock, cap);
      if (p.kind === "crumble") {     // fissures : on devine que ça ne tiendra pas
        for (let k = 0; k < 2; k++) {
          const crack = new THREE.Mesh(new THREE.BoxGeometry(0.05, 0.14, 2.65), crackMat);
          crack.position.set((k ? 0.25 : -0.2) * w, 0.03, 0); crack.rotation.y = (k ? 0.3 : -0.25);
          g.add(crack);
        }
      }
      if (t > 0.58 || p.kind === "ice") {
        const n = 2 + (i % 3);
        for (let k = 0; k < n; k++) {
          const ic = new THREE.Mesh(icicleGeo, icicleMat);
          ic.position.set((k / (n - 1 || 1) - 0.5) * w * 0.8, -0.9 - (k % 2) * 0.15, 1.1);
          ic.scale.y = 0.6 + ((i + k) % 4) * 0.3;
          g.add(ic);
        }
      }
      if (t < 0.32 && !big) for (let k = 0; k < 3; k++) {
        const c = new THREE.Color(flowerCols[Math.floor(frng() * flowerCols.length)]);
        fPos.push(x + (frng() - 0.5) * w, top + 0.12, (frng() - 0.5) * 2.2); fCol.push(c.r, c.g, c.b);
      }
      if (p.kind === "refuge") {
        // Petit plateau : le refuge au fond, le panneau à gauche.
        const h = hut(); h.position.set(w / 2 - 1.9, 0, -2.0); g.add(h);
        const b = board(p); b.position.set(-w / 2 + 1.3, 0, -1.3); g.add(b);
      } else if (p.kind === "plateau") {
        for (let k = 0; k < 5; k++) {   // cairn
          const st = new THREE.Mesh(roughen(new THREE.IcosahedronGeometry(0.42 - k * 0.06, 0), 0.06, i * 7 + k), mat(0x9a9187));
          st.position.set(w / 2 - 1.2, 0.3 + k * 0.5, -1.7); st.castShadow = true;
          g.add(st);
        }
        const b = board(p, 3); b.position.set(-w / 2 + 2, 0, -1.8); g.add(b);
      }
      platRoot.add(g); platGroups.push(g);
    }
    const geo = new THREE.BufferGeometry();
    geo.setAttribute("position", new THREE.Float32BufferAttribute(fPos, 3));
    geo.setAttribute("color", new THREE.Float32BufferAttribute(fCol, 3));
    platRoot.add(new THREE.Points(geo, new THREE.PointsMaterial({ size: 0.22, vertexColors: true, map: dotTexture(), transparent: true, depthWrite: false })));
    scene.add(platRoot);
  }
  buildPlatforms(map);
  {
    const geo = new THREE.BufferGeometry();
    geo.setAttribute("position", new THREE.Float32BufferAttribute(flowerPos, 3));
    geo.setAttribute("color", new THREE.Float32BufferAttribute(flowerCol, 3));
    scene.add(new THREE.Points(geo, new THREE.PointsMaterial({ size: 0.22, vertexColors: true, map: dotTexture(), transparent: true, depthWrite: false })));
  }

  // ─────────────── au-delà : sommets, nuages, ciel ───────────────
  for (let i = 0; i < 13; i++) {
    const h = 30 + rng() * 55, r = 22 + rng() * 25;
    const geo = roughen(new THREE.ConeGeometry(r, h, 9, 5), 2.5, 100 + i);
    const pos = geo.attributes.position, colors = [];
    for (let k = 0; k < pos.count; k++) {
      const tt = (pos.getY(k) + h / 2) / h;
      const cc = new THREE.Color(0x6f6a66).lerp(new THREE.Color(0xf5f8fb), tt > 0.5 ? 0.9 : 0);
      colors.push(cc.r, cc.g, cc.b);
    }
    geo.setAttribute("color", new THREE.Float32BufferAttribute(colors, 3));
    const m = new THREE.Mesh(geo, new THREE.MeshStandardMaterial({ vertexColors: true, flatShading: true, roughness: 1 }));
    const ang = Math.PI + (i / 12 - 0.5) * 2.6, d = 95 + rng() * 60;
    m.position.set(Math.sin(ang) * d, rimY - 14 + h / 2, Math.cos(ang) * d);
    scene.add(m);
  }

  const cloudTex = cloudTexture();
  const clouds = [];
  const addCloud = (y, spread, op) => {
    const sp = new THREE.Sprite(new THREE.SpriteMaterial({ map: cloudTex, transparent: true, opacity: op, depthWrite: false }));
    const s = 10 + rng() * 18;
    sp.scale.set(s * 1.6, s, 1);
    sp.position.set((rng() - 0.5) * 70, y + (rng() - 0.5) * spread, -24 + rng() * 34);
    sp.userData.drift = (rng() - 0.5) * 0.6;
    scene.add(sp); clouds.push(sp);
  };
  for (let i = 0; i < 170; i++) addCloud(cloudLo + rng() * (cloudHi - cloudLo), 10, 0.55);
  for (let i = 0; i < 40; i++) addCloud(rng() * climbTopY, 20, 0.35);          // nuages isolés
  for (let i = 0; i < 25; i++) addCloud(rimY + 10 + rng() * 30, 10, 0.5);

  const stars = makePoints(1600, 0xffffff, 1.6, 0, () => {
    const u = Math.random() * Math.PI * 2, v = Math.random() * 0.9 + 0.05;
    return [Math.cos(u) * Math.cos(v * Math.PI / 2) * 500, Math.sin(v * Math.PI / 2) * 500, Math.sin(u) * Math.cos(v * Math.PI / 2) * 500];
  }, { fog: false, sizeAttenuation: false });
  const orb = new THREE.Sprite(new THREE.SpriteMaterial({ map: stars.material.map, color: 0xfff3c4, fog: false, transparent: true, depthWrite: false }));
  orb.scale.setScalar(40);
  scene.add(stars, orb);

  const snow = makePoints(1400, 0xffffff, 0.12, 0.9, () => [(Math.random() - 0.5) * 60, Math.random() * 40, (Math.random() - 0.5) * 30]);
  scene.add(snow);
  // Lignes de vent, visibles pendant les rafales.
  const windLines = new THREE.LineSegments(new THREE.BufferGeometry().setAttribute("position",
    new THREE.Float32BufferAttribute(new Float32Array(80 * 6), 3)),
    new THREE.LineBasicMaterial({ color: 0xffffff, transparent: true, opacity: 0 }));
  windLines.frustumCulled = false;
  scene.add(windLines);
  const windSeeds = Array.from({ length: 80 }, () => [Math.random() * 60 - 30, Math.random() * 24 - 8, Math.random() * 16 - 6, 1 + Math.random() * 2]);

  // ─────────────── animation : ciel, météo, eau ───────────────
  const skyDayLow = new THREE.Color(0x9fbcd0), skyDayHigh = new THREE.Color(0x5f9fd6), skyNight = new THREE.Color(0x0b1430);
  const skyDusk = new THREE.Color(0xe08a5a), skyStorm = new THREE.Color(0x4a5560);
  const sunCol = new THREE.Color(0xfff1dc), moonCol = new THREE.Color(0x9fb4ff), duskCol = new THREE.Color(0xffa060);
  let storm = 0, flash = 0;
  const tmp = new THREE.Color();

  function update(dt, { now, player, stormTarget, wind, cave = 0 }) {
    const phase = (now / DAY) % 1;
    const elev = Math.sin(phase * Math.PI * 2);                     // > 0 : jour
    const day = smooth(-0.12, 0.22, elev), dusk = Math.max(0, 1 - Math.abs(elev) / 0.22) * 0.8;
    storm += (stormTarget - storm) * Math.min(1, dt * 0.5);
    flash = Math.max(0, flash - dt * 3);
    if (storm > 0.5 && Math.random() < dt * 0.15) flash = 1;        // éclairs

    const t = prog(player.y);
    const inCloud = smooth(cloudLo - 12, cloudLo + 4, player.y) * (1 - smooth(cloudHi - 4, cloudHi + 12, player.y));
    tmp.copy(skyDayLow).lerp(skyDayHigh, t).lerp(skyDusk, dusk * 0.5).lerp(skyNight, 1 - day);
    tmp.lerp(skyStorm, storm * (0.4 + 0.4 * day)).lerp(new THREE.Color(0xdde4ea), inCloud * 0.6 * (0.3 + 0.7 * day));
    // Au-dessus du dernier refuge : une brume épaisse, on ne voit plus que 2-3 corniches.
    // (Le grimpeur est à ~17 unités de la caméra : il reste toujours visible.)
    const murk = smooth(0.845, 0.875, t);
    tmp.lerp(new THREE.Color(0xc3ccd2).multiplyScalar(0.25 + 0.75 * day), murk * 0.85);
    tmp.lerp(new THREE.Color(0xffffff), flash * 0.5);
    scene.fog.color.copy(tmp); scene.background.copy(tmp);
    scene.fog.near = (30 - 20 * Math.max(storm, inCloud)) * (1 - murk) + 13 * murk;
    scene.fog.far = (180 + 140 * t) * (1 - 0.65 * storm) * (1 - 0.7 * inCloud) * (1 - murk) + 29 * murk;

    hemi.intensity = (0.3 + 0.8 * day) * (1 - 0.35 * storm) + flash * 2;
    hemi.color.copy(new THREE.Color(0xdbe9f5)).lerp(new THREE.Color(0x6c7fb8), 1 - day);
    const moonUp = day < 0.5;
    sun.color.copy(moonUp ? moonCol : sunCol).lerp(duskCol, moonUp ? 0 : dusk);
    sun.intensity = (moonUp ? 0.55 : 2.3 * day) * (1 - 0.6 * storm);
    // Le soleil (ou la lune) tourne autour du cirque ; la lumière vient toujours d'en haut.
    const az = phase * Math.PI * 2, e = 0.45 + 0.5 * Math.abs(elev);
    sun.position.set(player.x + Math.cos(az) * 30 * (1 - e), player.y + 30 * e + 6, 22);
    sun.target.position.set(player.x, player.y, 0);
    headlamp.position.set(player.x, player.y + 1.3, 1.2);
    headlamp.intensity = Math.max(1 - day, storm * 0.8) * 3;

    orb.material.color.set(moonUp ? 0xe8eeff : 0xfff3c4);
    orb.material.opacity = (1 - storm) * (1 - inCloud) * (1 - murk) * (moonUp ? 0.9 : 1);
    orb.position.set(player.x - Math.cos(az) * 200, player.y + 120 + Math.abs(elev) * 140, -350);
    stars.position.set(player.x, player.y, 0);
    stars.material.opacity = (1 - day) * (1 - storm) * (1 - inCloud) * (1 - murk);

    for (const [tex, speed, pts] of animated) {
      if (tex) tex.offset.y += dt * speed;
      if (pts) {
        const a = pts.geometry.attributes.position;
        for (let i = 0; i < a.count; i++) {
          if (pts.userData.mist) { let y = a.getY(i) + dt * (0.6 + (i % 5) * 0.2); if (y > 5) y = 0; a.setY(i, y); }
          else {   // fumée de cheminée : hauteur relative gardée à part (pas la position absolue)
            const h = pts.userData.h;
            h[i] += dt * (0.5 + (i % 4) * 0.15);
            if (h[i] > 6) h[i] -= 6;
            const y = h[i];
            a.setXYZ(i, pts.userData.origin.x + y * 0.4 + Math.sin(y + i) * 0.2, pts.userData.origin.y + y, pts.userData.origin.z + Math.cos(y * 1.3 + i) * 0.2);
          }
        }
        a.needsUpdate = true;
      }
    }
    for (const cl of clouds) { cl.position.x += cl.userData.drift * dt; if (Math.abs(cl.position.x) > 40) cl.userData.drift *= -1; }

    const sp = snow.geometry.attributes.position;
    for (let i = 0; i < sp.count; i++) {
      let y = sp.getY(i) - dt * (1.2 + (i % 7) * 0.15) * (1 + storm);
      let x = sp.getX(i) + dt * wind * 0.12;
      if (y < player.y - 15) y += 40;
      if (y > player.y + 25) y -= 40;
      if (x > player.x + 30) x -= 60; else if (x < player.x - 30) x += 60;
      sp.setXY(i, x, y);
    }
    sp.needsUpdate = true;
    snow.material.opacity = clamp(0.1 + 0.8 * Math.max(t - 0.45, 0) * 2 + storm * 0.8, 0, 1);

    const wl = windLines.geometry.attributes.position;
    for (let i = 0; i < windSeeds.length; i++) {
      const s = windSeeds[i];
      s[0] += dt * wind * 0.25 * s[3];
      if (s[0] > 30) s[0] -= 60; else if (s[0] < -30) s[0] += 60;
      const x = player.x + s[0], y = player.y + s[1], len = Math.sign(wind) * 1.5 * s[3];
      wl.setXYZ(i * 2, x, y, s[2]); wl.setXYZ(i * 2 + 1, x - len, y, s[2]);
    }
    wl.needsUpdate = true;
    windLines.material.opacity = Math.min(0.5, Math.abs(wind) / 250);

    // Sous terre (la grotte de Casteret) : noir, brouillard court, la frontale seule.
    if (cave > 0) {
      scene.fog.color.lerp(caveDark, cave); scene.background.copy(scene.fog.color);
      scene.fog.near += (3 - scene.fog.near) * cave;
      scene.fog.far += (24 - scene.fog.far) * cave;
      hemi.intensity = hemi.intensity * (1 - cave) + 0.35 * cave;
      sun.intensity *= 1 - cave;
      headlamp.intensity = headlamp.intensity * (1 - cave) + 9 * cave;
      headlamp.distance = 16 + 10 * cave; headlamp.decay = 1.2 - 0.4 * cave;
      headlamp.position.z = 1.2 + 2.3 * cave;
      orb.material.opacity *= 1 - cave; stars.material.opacity *= 1 - cave;
      snow.material.opacity *= 1 - cave; windLines.material.opacity *= 1 - cave;
    }
  }
  const caveDark = new THREE.Color(0x07090b);

  addEventListener("resize", () => { camera.aspect = innerWidth / innerHeight; camera.updateProjectionMatrix(); });

  return { scene, camera, X3, Y3, topY, climbTopY, prog, plats3d, platGroups, update, buildPlatforms };
}

function waterTexture(ripples = false) {
  const c = document.createElement("canvas"); c.width = 64; c.height = 256;
  const ctx = c.getContext("2d");
  ctx.fillStyle = ripples ? "rgba(140,190,220,1)" : "rgba(220,235,245,.35)"; ctx.fillRect(0, 0, 64, 256);
  for (let i = 0; i < 90; i++) {
    ctx.fillStyle = `rgba(255,255,255,${0.25 + Math.random() * 0.6})`;
    if (ripples) ctx.fillRect(Math.random() * 64, Math.random() * 256, 4 + Math.random() * 12, 1 + Math.random() * 2);
    else ctx.fillRect(Math.random() * 64, Math.random() * 256, 1 + Math.random() * 2, 20 + Math.random() * 60);
  }
  const tex = new THREE.CanvasTexture(c);
  tex.wrapS = tex.wrapT = THREE.RepeatWrapping;
  return tex;
}

function cloudTexture() {
  const c = document.createElement("canvas"); c.width = 256; c.height = 160;
  const ctx = c.getContext("2d");
  for (let i = 0; i < 18; i++) {
    const x = 70 + Math.random() * 116, y = 60 + Math.random() * 40;
    const r = Math.min(30 + Math.random() * 45, x, 256 - x, y, 160 - y) - 2;   // jamais coupé au bord
    const g = ctx.createRadialGradient(x, y, 0, x, y, r);
    g.addColorStop(0, "rgba(255,255,255,.55)"); g.addColorStop(1, "rgba(255,255,255,0)");
    ctx.fillStyle = g; ctx.fillRect(0, 0, 256, 160);
  }
  return new THREE.CanvasTexture(c);
}
