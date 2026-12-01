// Maya's room at night: a saturated, hand-painted 3D toon interior (ink-outlined by look/ink.ts, two-tone lit by
// look/shade.ts). Warm desk-lamp key with violet-blue shade by default; the explanation and the ending shift to night
// blue. Our own layout and textures; the floor reuses the painted planks from look/paint.ts.
import * as THREE from "three";
import { twoTone, TONE, CHAR } from "./look/shade";
import { NOINK } from "./look/ink";
import { planksHD, rep, rng } from "./look/paint";
import { blueAt, notesOn, LINES } from "./story";

type C3 = [number, number, number];
type Preset = { lit: C3; shade: C3; lift: C3; sat: number; charTint: C3; charShade: number; charGrad: number; bodyGrad: number; sideTint: C3; sunCol: string };
const ROOM: Preset = {
  lit: [1.55, 1.34, 1.06], shade: [0.36, 0.33, 0.56], lift: [0.05, 0.04, 0.12], sat: 1.1,
  charTint: [1.0, 0.92, 0.84], charShade: 0.86, charGrad: 0.08, bodyGrad: 0.22, sideTint: [0.88, 0.86, 0.98], sunCol: "#ffd9a8",
};
const BLUE: Preset = {
  lit: [0.82, 0.95, 1.5], shade: [0.2, 0.21, 0.46], lift: [0.03, 0.04, 0.15], sat: 1.12,
  charTint: [0.84, 0.92, 1.06], charShade: 0.86, charGrad: 0.1, bodyGrad: 0.25, sideTint: [0.82, 0.84, 1.0], sunCol: "#b8d0ff",
};

// ---------------- painted textures (Canvas2D, cached) ----------------
const cache = new Map<string, THREE.CanvasTexture>();
const paint = (key: string, w: number, h: number, draw: (g: CanvasRenderingContext2D, r: () => number) => void, wrap = true) => {
  let t = cache.get(key);
  if (t) return t;
  const cv = document.createElement("canvas"); cv.width = w; cv.height = h;
  draw(cv.getContext("2d")!, rng(key.length * 97 + key.charCodeAt(0)));
  t = new THREE.CanvasTexture(cv); t.colorSpace = THREE.SRGBColorSpace; t.anisotropy = 8;
  if (wrap) t.wrapS = t.wrapT = THREE.RepeatWrapping;
  cache.set(key, t);
  return t;
};
/** soft hand-painted plaster: base colour + large low-contrast brush blotches */
const plaster = (key: string, base: string, a: string, b: string) => paint(key, 1024, 1024, (g, r) => {
  g.fillStyle = base; g.fillRect(0, 0, 1024, 1024);
  for (let i = 0; i < 260; i++) {
    g.globalAlpha = 0.05 + 0.06 * r(); g.fillStyle = r() < 0.5 ? a : b;
    const x = r() * 1024, y = r() * 1024, rx = 30 + 90 * r(), ry = rx * (0.4 + 0.5 * r());
    g.beginPath(); g.ellipse(x, y, rx, ry, r() * 3, 0, Math.PI * 2); g.fill();
  }
  g.globalAlpha = 1;
});
const wainscot = (key: string, base: string) => paint(key, 1024, 512, (g, r) => {
  g.fillStyle = base; g.fillRect(0, 0, 1024, 512);
  for (let x = 0; x < 1024; x += 128) {
    g.fillStyle = "rgba(20,16,30,0.55)"; g.fillRect(x, 0, 5, 512);
    g.fillStyle = "rgba(255,255,255,0.10)"; g.fillRect(x + 6, 0, 10, 512);
    for (let i = 0; i < 6; i++) { g.fillStyle = `rgba(0,0,0,${0.03 + 0.04 * r()})`; g.fillRect(x + 20 + r() * 90, r() * 512, 3, 40 + r() * 120); }
  }
});
const rugTex = () => paint("rug", 1024, 1024, (g) => {
  const cols = ["#e0663a", "#f2c76a", "#2f8f87", "#f4ead2", "#c4436b", "#f2c76a", "#2f8f87"];
  for (let i = 0; i < cols.length; i++) {
    g.beginPath(); g.arc(512, 512, 500 - i * 66, 0, Math.PI * 2); g.fillStyle = cols[i]; g.fill();
    g.lineWidth = 6; g.strokeStyle = "rgba(40,20,30,0.45)"; g.stroke();
  }
  for (let a = 0; a < 48; a++) { const t = (a / 48) * Math.PI * 2; g.fillStyle = "#f4ead2"; g.beginPath(); g.arc(512 + 432 * Math.cos(t), 512 + 432 * Math.sin(t), 10, 0, Math.PI * 2); g.fill(); }
}, false);
const skyTex = () => paint("sky", 1024, 768, (g, r) => {
  const gr = g.createLinearGradient(0, 0, 0, 768);
  gr.addColorStop(0, "#1b2357"); gr.addColorStop(0.55, "#3b3a86"); gr.addColorStop(0.85, "#8a5a9e"); gr.addColorStop(1, "#d78a8e");
  g.fillStyle = gr; g.fillRect(0, 0, 1024, 768);
  for (let i = 0; i < 90; i++) { g.fillStyle = `rgba(255,250,230,${0.4 + 0.6 * r()})`; g.beginPath(); g.arc(r() * 1024, r() * 420, 1.5 + 2.5 * r(), 0, Math.PI * 2); g.fill(); }
  const mg = g.createRadialGradient(760, 170, 30, 760, 170, 170); mg.addColorStop(0, "rgba(255,240,200,0.55)"); mg.addColorStop(1, "rgba(255,240,200,0)");
  g.fillStyle = mg; g.fillRect(560, 0, 400, 360);
  g.fillStyle = "#fff1c4"; g.beginPath(); g.arc(760, 170, 58, 0, Math.PI * 2); g.fill();
  g.fillStyle = "#3b3a86"; g.beginPath(); g.arc(785, 152, 52, 0, Math.PI * 2); g.fill(); // crescent
  let x = -10;
  while (x < 1024) {
    const w = 60 + r() * 110, h = 120 + r() * 300;
    g.fillStyle = "#17163a"; g.fillRect(x, 768 - h, w, h);
    g.fillStyle = "#0d0c26"; g.fillRect(x + w - 8, 768 - h, 8, h);
    for (let wy = 768 - h + 16; wy < 760; wy += 26) for (let wx = x + 10; wx < x + w - 14; wx += 20) if (r() < 0.32) { g.fillStyle = r() < 0.7 ? "#ffd47a" : "#9fd4ff"; g.fillRect(wx, wy, 9, 12); }
    x += w + 4;
  }
}, false);
const posterTex = () => paint("poster", 512, 720, (g) => {
  g.fillStyle = "#f3e6cc"; g.fillRect(0, 0, 512, 720);
  g.fillStyle = "#2b2050"; g.fillRect(28, 28, 456, 664);
  const cols = ["#ff7aa2", "#ffd166", "#7ae0ff", "#9cf28a"];
  for (let i = 0; i < 17; i++) { const h = 60 + 240 * Math.abs(Math.sin(i * 1.7) * Math.cos(i * 0.6)); g.fillStyle = cols[i % 4]; g.beginPath(); g.roundRect(56 + i * 24, 360 - h / 2, 14, h, 7); g.fill(); }
  g.fillStyle = "#ffd166"; g.beginPath(); g.arc(256, 590, 46, 0, Math.PI * 2); g.fill();
  g.fillStyle = "#2b2050"; g.beginPath(); g.roundRect(240, 556, 32, 54, 16); g.fill();
}, false);
const frameArt = () => paint("art", 640, 480, (g) => {
  const gr = g.createLinearGradient(0, 0, 0, 480); gr.addColorStop(0, "#7cc6e8"); gr.addColorStop(1, "#f6d39a");
  g.fillStyle = gr; g.fillRect(0, 0, 640, 480);
  g.fillStyle = "#3f8f5a"; g.beginPath(); g.moveTo(0, 480); g.lineTo(0, 330); g.quadraticCurveTo(200, 230, 360, 330); g.quadraticCurveTo(500, 400, 640, 300); g.lineTo(640, 480); g.fill();
  g.fillStyle = "#2c6b48"; g.beginPath(); g.moveTo(0, 480); g.lineTo(0, 400); g.quadraticCurveTo(300, 330, 640, 420); g.lineTo(640, 480); g.fill();
  g.fillStyle = "#fff3c4"; g.beginPath(); g.arc(470, 140, 52, 0, Math.PI * 2); g.fill();
}, false);
const clockTex = () => paint("clock", 512, 512, (g) => {
  g.fillStyle = "#fbf3e2"; g.beginPath(); g.arc(256, 256, 250, 0, Math.PI * 2); g.fill();
  g.strokeStyle = "#241726"; g.lineCap = "round";
  for (let i = 0; i < 12; i++) { const a = (i / 12) * Math.PI * 2; g.lineWidth = 14; g.beginPath(); g.moveTo(256 + 190 * Math.cos(a), 256 + 190 * Math.sin(a)); g.lineTo(256 + 220 * Math.cos(a), 256 + 220 * Math.sin(a)); g.stroke(); }
  g.lineWidth = 20; g.beginPath(); g.moveTo(256, 256); g.lineTo(256 + 110 * Math.cos(-1.2), 256 + 110 * Math.sin(-1.2)); g.stroke();
  g.lineWidth = 14; g.beginPath(); g.moveTo(256, 256); g.lineTo(256 + 170 * Math.cos(0.4), 256 + 170 * Math.sin(0.4)); g.stroke();
}, false);
const logoTex = () => paint("logo", 256, 256, (g) => {
  g.translate(128, 128); g.fillStyle = "#ffffff";
  for (let i = 0; i < 8; i++) { g.rotate(Math.PI / 4); g.beginPath(); g.ellipse(0, -52, 13, 50, 0, 0, Math.PI * 2); g.fill(); }
  g.beginPath(); g.arc(0, 0, 22, 0, Math.PI * 2); g.fill();
}, false);

// ---------------- helpers ----------------
const mat = (color: string, map?: THREE.Texture) => twoTone(new THREE.MeshLambertMaterial({ color, map: map ?? null }));
const glow = (r: number, g: number, b: number, map?: THREE.Texture) => {
  const m = new THREE.MeshBasicMaterial({ color: new THREE.Color(r, g, b), map: map ?? null, transparent: !!map, depthWrite: !map });
  return m;
};

export class World {
  root = new THREE.Group();
  private sun: THREE.DirectionalLight;
  private logo: THREE.MeshBasicMaterial;
  private bulbs: THREE.MeshBasicMaterial[] = [];
  private sky: THREE.MeshBasicMaterial;

  constructor() {
    const add = (geo: THREE.BufferGeometry, m: THREE.Material, x: number, y: number, z: number, o: { rx?: number; ry?: number; rz?: number; noInk?: boolean; shadow?: boolean } = {}) => {
      const mesh = new THREE.Mesh(geo, m);
      mesh.position.set(x, y, z); mesh.rotation.set(o.rx ?? 0, o.ry ?? 0, o.rz ?? 0);
      mesh.castShadow = o.shadow ?? true; mesh.receiveShadow = true;
      if (o.noInk) mesh.layers.set(NOINK);
      this.root.add(mesh);
      return mesh;
    };
    const box = (w: number, h: number, d: number, m: THREE.Material, x: number, y: number, z: number, o = {}) => add(new THREE.BoxGeometry(w, h, d), m, x, y, z, o);
    const cyl = (rt: number, rb: number, h: number, m: THREE.Material, x: number, y: number, z: number, o = {}, seg = 28) => add(new THREE.CylinderGeometry(rt, rb, h, seg), m, x, y, z, o);

    // key light = the "sun" of the two-tone model (desk-lamp side, upper left front)
    this.sun = new THREE.DirectionalLight("#ffd9a8", 2.5);
    this.sun.position.set(-2.4, 3.4, 1.6); this.sun.target.position.set(0.2, 0.6, -1.4);
    this.sun.castShadow = true; this.sun.shadow.mapSize.set(2048, 2048);
    Object.assign(this.sun.shadow.camera, { left: -4, right: 4, top: 4, bottom: -4, near: 0.5, far: 12 });
    this.sun.shadow.bias = -0.0004; this.sun.shadow.normalBias = 0.02;
    this.root.add(this.sun, this.sun.target);

    // shell
    const floor = rep(planksHD(), 3, 3);
    box(7, 0.1, 8, mat("#ffffff", floor), 0, -0.05, 0.6, { shadow: false });
    box(7, 0.06, 8, mat("#f1e6d6"), 0, 2.93, 0.6, { shadow: false });
    const wallBack = mat("#ffffff", rep(plaster("wallB", "#f2b45a", "#e39a3c", "#ffd38a"), 2, 1));
    const wallSide = mat("#ffffff", rep(plaster("wallS", "#4fa3b8", "#3c8ea6", "#6cc0d0"), 2, 1));
    const wain = mat("#ffffff", rep(wainscot("wainB", "#c4553f"), 3, 1));
    const wainS = mat("#ffffff", rep(wainscot("wainS", "#2f6f86"), 3, 1));
    const trim = mat("#f7efe0");
    // back wall z = -3 with a window hole x -1.6..-0.4, y 1.0..2.2
    const WZ = -3.05;
    box(2.0, 1.95, 0.1, wallBack, -2.6, 1.925, WZ); box(4.2, 1.95, 0.1, wallBack, 1.7, 1.925, WZ);
    box(1.2, 0.0001 + 0.7, 0.1, wallBack, -1.0, 2.55, WZ); box(1.2, 0.05, 0.1, wallBack, -1.0, 0.975, WZ);
    box(7, 0.95, 0.12, wain, 0, 0.475, WZ + 0.03, { shadow: false });
    box(7, 0.06, 0.18, trim, 0, 0.97, WZ + 0.05); box(7, 0.12, 0.16, trim, 0, 0.06, WZ + 0.06);
    // side walls x = -2.6 / 2.6
    for (const s of [-1, 1]) {
      box(0.1, 1.95, 8, wallSide, s * 2.65, 1.925, 0.6, { shadow: false });
      box(0.12, 0.95, 8, wainS, s * 2.62, 0.475, 0.6, { shadow: false });
      box(0.18, 0.06, 8, trim, s * 2.58, 0.97, 0.6); box(0.16, 0.12, 8, trim, s * 2.58, 0.06, 0.6);
    }
    // window: trim frame, cross mullion, sill, curtains, night sky behind (unlit, no ink)
    const wf = mat("#fbf6ec");
    box(1.34, 0.09, 0.16, wf, -1.0, 2.245, -2.98); box(1.34, 0.09, 0.16, wf, -1.0, 0.955, -2.98);
    box(0.09, 1.3, 0.16, wf, -1.655, 1.6, -2.98); box(0.09, 1.3, 0.16, wf, -0.345, 1.6, -2.98);
    box(0.05, 1.2, 0.06, wf, -1.0, 1.6, -3.0); box(1.2, 0.05, 0.06, wf, -1.0, 1.6, -3.0);
    box(1.5, 0.05, 0.28, wf, -1.0, 0.93, -2.9);
    const curtain = mat("#c4436b");
    for (const s of [-1, 1]) for (let i = 0; i < 4; i++) cyl(0.07, 0.09, 1.75, curtain, -1.0 + s * (0.78 + i * 0.1), 1.55, -2.9 + 0.03 * (i % 2), {}, 12);
    cyl(0.025, 0.025, 2.0, mat("#6b4a2a"), -1.0, 2.42, -2.9, { rz: Math.PI / 2 });
    this.sky = new THREE.MeshBasicMaterial({ map: skyTex() });
    add(new THREE.PlaneGeometry(3.2, 2.4), this.sky, -1.0, 1.55, -3.9, { noInk: true, shadow: false });

    // poster + framed art + clock
    box(0.66, 0.92, 0.04, mat("#2a2238"), 0.55, 1.95, -2.98);
    add(new THREE.PlaneGeometry(0.58, 0.84), mat("#ffffff", posterTex()), 0.55, 1.95, -2.955, { shadow: false });
    box(0.06, 0.78, 1.02, mat("#8a5a34"), -2.57, 1.75, -0.9);
    add(new THREE.PlaneGeometry(0.9, 0.66), mat("#ffffff", frameArt()), -2.535, 1.75, -0.9, { ry: Math.PI / 2, shadow: false });
    cyl(0.24, 0.24, 0.05, mat("#c4436b"), -2.58, 2.35, -2.1, { rz: Math.PI / 2 });
    add(new THREE.CircleGeometry(0.2, 40), mat("#ffffff", clockTex()), -2.55, 2.35, -2.1, { ry: Math.PI / 2, shadow: false });

    // shelf with books + a plant
    const wood = mat("#a8693c"), woodD = mat("#7a4a2a");
    box(1.25, 0.05, 0.26, wood, 1.7, 1.55, -2.86);
    for (const x of [1.2, 2.2]) box(0.04, 0.16, 0.2, woodD, x, 1.46, -2.88);
    const r = rng(7), bookCols = ["#e2453c", "#2f8f87", "#f2c230", "#3f6fb5", "#c4436b", "#5d7a3a", "#f4ead2", "#7b5ac9"];
    let bx = 1.16;
    for (let i = 0; i < 9; i++) {
      const w = 0.045 + 0.03 * r(), h = 0.2 + 0.12 * r();
      box(w, h, 0.18, mat(bookCols[i % bookCols.length]), bx + w / 2, 1.575 + h / 2, -2.86, { rz: i === 6 ? 0.25 : 0 });
      bx += w + 0.008;
    }
    cyl(0.09, 0.07, 0.16, mat("#e0663a"), 2.0, 1.655, -2.86);
    for (let i = 0; i < 6; i++) add(new THREE.SphereGeometry(0.08, 14, 10), mat("#3f9a55"), 2.0 + 0.09 * Math.cos(i), 1.8 + 0.05 * (i % 3), -2.86 + 0.06 * Math.sin(i), {});

    // big corner plant
    cyl(0.24, 0.18, 0.5, mat("#e0663a"), -2.15, 0.25, -2.55);
    for (let i = 0; i < 9; i++) {
      const a = i * 0.7, h = 0.9 + 0.4 * ((i * 37) % 10) / 10;
      add(new THREE.ConeGeometry(0.09, 0.75, 10), mat(i % 2 ? "#3f9a55" : "#2c7a45"), -2.15 + 0.22 * Math.cos(a), 0.5 + h * 0.45, -2.55 + 0.22 * Math.sin(a), { rx: 0.35 * Math.sin(a), rz: -0.35 * Math.cos(a) });
    }

    // door on the right wall
    box(0.08, 2.15, 1.05, mat("#f7efe0"), 2.6, 1.075, 1.6);
    box(0.06, 2.0, 0.9, mat("#8a4f8c"), 2.57, 1.0, 1.6);
    add(new THREE.SphereGeometry(0.04, 12, 10), mat("#f2c230"), 2.52, 1.0, 1.25);

    // rug
    add(new THREE.CircleGeometry(1.75, 64), mat("#ffffff", rugTex()), 0, 0.006, -0.55, { rx: -Math.PI / 2, shadow: false });

    // desk
    const top = mat("#b8773f");
    box(1.8, 0.06, 0.72, top, 0, 0.75, -1.3);
    for (const [x, z] of [[-0.85, -1.62], [-0.85, -0.98], [0.85, -1.62], [0.85, -0.98]]) box(0.06, 0.72, 0.06, woodD, x, 0.36, z);
    box(0.46, 0.66, 0.66, mat("#d98a4a"), 0.58, 0.39, -1.3);
    for (const y of [0.55, 0.3]) { box(0.4, 0.2, 0.02, mat("#e8a060"), 0.58, y, -0.96); box(0.12, 0.025, 0.03, mat("#6b4a2a"), 0.58, y + 0.03, -0.945); }
    // chair behind Maya
    box(0.56, 0.66, 0.07, mat("#3b3f52"), 0, 1.0, -2.3); box(0.52, 0.08, 0.5, mat("#3b3f52"), 0, 0.62, -2.05);
    cyl(0.03, 0.03, 0.58, mat("#2a2a30"), 0, 0.31, -2.05);
    // laptop: screen faces Maya (-z), its back with the glowing mark faces the room
    const alu = mat("#c9ced6");
    box(0.4, 0.022, 0.27, alu, 0.02, 0.792, -1.27);
    const lid = new THREE.Group(); lid.position.set(0.02, 0.8, -1.14); lid.rotation.x = 0.28; this.root.add(lid);
    const lidMesh = new THREE.Mesh(new THREE.BoxGeometry(0.4, 0.27, 0.014), alu); lidMesh.position.set(0, 0.135, 0); lidMesh.castShadow = true; lidMesh.receiveShadow = true; lid.add(lidMesh);
    this.logo = glow(2.6, 1.55, 0.9, logoTex());
    const lg = new THREE.Mesh(new THREE.PlaneGeometry(0.09, 0.09), this.logo); lg.position.set(0, 0.14, 0.0085); lg.layers.set(NOINK); lid.add(lg);
    const scr = new THREE.Mesh(new THREE.PlaneGeometry(0.37, 0.24), glow(1.3, 1.6, 2.2)); scr.position.set(0, 0.135, -0.0085); scr.rotation.y = Math.PI; scr.layers.set(NOINK); lid.add(scr);
    // desk lamp (left), mug, unused fancy microphone (right)
    const teal = mat("#2f8f87");
    cyl(0.1, 0.12, 0.03, teal, -0.66, 0.795, -1.45);
    cyl(0.015, 0.015, 0.42, teal, -0.66, 1.0, -1.45, { rz: 0.25 });
    add(new THREE.ConeGeometry(0.11, 0.16, 24, 1, true), teal, -0.58, 1.2, -1.38, { rx: 0.5, rz: -0.6 });
    const bulb = glow(3.2, 2.5, 1.5); this.bulbs.push(bulb);
    add(new THREE.SphereGeometry(0.045, 16, 12), bulb, -0.56, 1.16, -1.36, { noInk: true, shadow: false });
    cyl(0.05, 0.05, 0.11, mat("#f4ead2"), 0.42, 0.835, -1.02);
    add(new THREE.TorusGeometry(0.03, 0.01, 8, 16), mat("#f4ead2"), 0.48, 0.835, -1.02, { ry: Math.PI / 2 });
    cyl(0.06, 0.07, 0.02, mat("#2a2a30"), 0.62, 0.79, -1.55);
    cyl(0.012, 0.012, 0.24, mat("#2a2a30"), 0.62, 0.92, -1.55);
    add(new THREE.CapsuleGeometry(0.045, 0.09, 6, 14), mat("#9aa0a8"), 0.62, 1.1, -1.55);
    // pendant lamp over the desk
    cyl(0.008, 0.008, 0.55, mat("#2a2a30"), 0.2, 2.62, -1.4);
    add(new THREE.ConeGeometry(0.2, 0.18, 28, 1, true), mat("#f2c230"), 0.2, 2.28, -1.4);
    const bulb2 = glow(3.0, 2.4, 1.6); this.bulbs.push(bulb2);
    add(new THREE.SphereGeometry(0.05, 16, 12), bulb2, 0.2, 2.2, -1.4, { noInk: true, shadow: false });
  }

  /** per-frame: blend the light preset, pulse the laptop mark */
  update(f: number) {
    const k = blueAt(f);
    const L = <T extends number[]>(a: T, b: T) => a.map((v, i) => v + (b[i] - v) * k) as T;
    const lit = L(ROOM.lit, BLUE.lit), shade = L(ROOM.shade, BLUE.shade), lift = L(ROOM.lift, BLUE.lift);
    TONE.uLitCol.value.set(...lit); TONE.uShadeCol.value.set(...shade); TONE.uShadeLift.value.set(...lift);
    TONE.uSat.value = ROOM.sat + (BLUE.sat - ROOM.sat) * k;
    CHAR.uCharTint.value.set(...L(ROOM.charTint, BLUE.charTint)); CHAR.uSideTint.value.set(...L(ROOM.sideTint, BLUE.sideTint));
    CHAR.uCharShade.value = ROOM.charShade; CHAR.uGrad.value = ROOM.charGrad + (BLUE.charGrad - ROOM.charGrad) * k;
    CHAR.uBodyGrad.value = ROOM.bodyGrad + (BLUE.bodyGrad - ROOM.bodyGrad) * k;
    this.sun.color.set(ROOM.sunCol).lerp(new THREE.Color(BLUE.sunCol), k);
    const typing = f >= LINES[1].a && f < LINES[2].a;
    const pulse = typing || notesOn(f) ? 1.3 + 0.5 * Math.sin(f / 3) : 1;
    this.logo.color.setRGB(2.6 * pulse, 1.55 * pulse, 0.9 * pulse);
    this.sky.color.setScalar(1 - 0.15 * k);
  }
}
