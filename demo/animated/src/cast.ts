// Our cast for the demo: Maya (the creator) and the voices she summons, drawn with the toon.ts kit as lit camera-facing
// cards in the 3D room. Card/pool/material approach follows templates/bridge/cast.ts of
// mromidev/claude-animated-shorts (MIT); the characters and their props are our own.
import * as THREE from "three";
import { Pen, bodyFront, INK, SKINS, Outfit, fxBurst, fxPuff, fxNote, fxContact, MouthK } from "./look/toon";
import { NOINK } from "./look/ink";
import { cardShade, blobMaterial, CARD_K } from "./look/cardshade";
import { SPOT, Who, presence, exprAt, talking, blinkAt, pops, notesOn, V3 } from "./story";

// ---------------- canvas pool (one canvas per distinct drawing) ----------------
type Entry = { cv: HTMLCanvasElement; tex: THREE.CanvasTexture; w: number; h: number };
type Req = { key: string; w: number; h: number; k: number; draw: (p: Pen) => void; tex?: THREE.CanvasTexture };
class Pool {
  private live = new Map<string, Entry>();
  private free: Entry[] = [];
  private reqs: Req[] = [];
  req(key: string, w: number, h: number, k: number, draw: (p: Pen) => void) { const r: Req = { key: `${w}x${h}|${key}`, w, h, k, draw }; this.reqs.push(r); return r; }
  flush() {
    const want = new Map<string, Req[]>();
    for (const r of this.reqs) { const l = want.get(r.key); if (l) l.push(r); else want.set(r.key, [r]); }
    for (const [key, e] of this.live) if (!want.has(key)) { this.live.delete(key); this.free.push(e); }
    for (const [key, rs] of want) {
      let e = this.live.get(key);
      if (!e) {
        const r = rs[0], i = this.free.findIndex((x) => x.w === r.w && x.h === r.h);
        if (i >= 0) e = this.free.splice(i, 1)[0];
        else {
          const cv = document.createElement("canvas"); cv.width = r.w; cv.height = r.h;
          const tex = new THREE.CanvasTexture(cv); tex.colorSpace = THREE.SRGBColorSpace; tex.anisotropy = 8;
          e = { cv, tex, w: r.w, h: r.h };
        }
        const g = e.cv.getContext("2d")!;
        g.setTransform(1, 0, 0, 1, 0, 0); g.clearRect(0, 0, e.w, e.h); g.setTransform(r.k, 0, 0, r.k, 0, 0);
        r.draw(new Pen(g));
        e.tex.needsUpdate = true;
        this.live.set(key, e);
      }
      for (const r of rs) r.tex = e.tex;
    }
    this.reqs = [];
  }
}

// ---------------- characters (600 x 1000 design canvas, soles at y = 975) ----------------
const LIGHT = (-120 * Math.PI) / 180; // key from the upper left on screen (the desk lamp side)
const MAYA: Outfit = { jacket: "#2fa39a", pants: "#3b3f52", boots: "#f4f1ea", hat: "hair", hair: "#4a2c22", skin: SKINS[1] };
const HYPE: Outfit = { jacket: "#e2453c", pants: "#2f3a5a", boots: INK, hat: "cap", cap: "#f2c230", skin: SKINS[3] };
const DOC: Outfit = { jacket: "#8a6a3f", pants: "#4a4034", boots: "#3a2a1e", hat: "hair", hair: "#d8d4cc", moustache: "#d8d4cc", build: "stout", skin: SKINS[0] };
const PIRATE: Outfit = { jacket: "#1f3d7a", pants: "#e9e4d8", boots: INK, moustache: "#3a2418", belt: "#7a4b2a", buttons: "#e8c45a", skin: SKINS[2] };
const ROBOT: Outfit = { jacket: "#9aa6b2", pants: "#6b7682", boots: "#4a525c", skin: "#c8d0d8", buttons: "#3fd0e0" };
const ASTRO: Outfit = { jacket: "#f2f2f0", pants: "#e4e4e2", boots: "#9aa0a8", skin: SKINS[0] };
const VILLAIN: Outfit = { jacket: "#2a2238", pants: "#1d1b22", boots: INK, hat: "tophat", moustache: "#1d1b22", build: "stout", skin: SKINS[2] };

type Opts = { expr: string; mouth?: MouthK; blink: boolean; f: number };
// head centre in design units: standing adults ~(300, 309), seated (300, 576); head half-width ~118
const drawers: Record<Who, (p: Pen, o: Opts) => void> = {
  maya: (p, o) => {
    p.ell(300 + 112, 560, 44, 70, "#4a2c22", 10, 0, 360, -20); // ponytail, behind the head
    bodyFront(p, MAYA, { mode: "sit", expr: o.expr as never, mouth: o.mouth, blink: o.blink, light: LIGHT, seed: 4 });
  },
  hype: (p, o) => {
    bodyFront(p, HYPE, { mode: "stand", expr: o.expr as never, mouth: o.mouth, blink: o.blink, wave: 1, light: LIGHT, seed: 9 });
    // megaphone held up by the raised right hand, bell pointing out to screen right
    p.poly([[392, 352], [520, 286], [540, 402], [396, 372]], "#f2c230", 10);
    p.ell(530, 344, 18, 60, "#c98f1a", 9);
    p.poly([[372, 346], [396, 340], [400, 378], [376, 382]], "#3a3d47", 8);
  },
  doc: (p, o) => {
    bodyFront(p, DOC, { mode: "stand", expr: o.expr as never, mouth: o.mouth, blink: o.blink, light: LIGHT, seed: 17 });
    p.poly([[300, 446], [262, 428], [262, 466]], "#b03a3a", 7); p.poly([[300, 446], [338, 428], [338, 466]], "#b03a3a", 7); p.dot(300, 446, 9, "#8a2a2a");
  },
  pirate: (p, o) => {
    bodyFront(p, PIRATE, { mode: "stand", expr: o.expr as never, mouth: o.mouth, blink: o.blink, wave: 0.6, light: LIGHT, seed: 21 });
    p.poly([[150, 236], [300, 120], [450, 236], [380, 214], [300, 232], [220, 214]], "#1b1a20", 11); // tricorn
    p.stroke([[190, 226], [300, 140], [410, 226]], 7, "#e8c45a");
    p.dot(300, 168, 18, "#f4f1ea"); p.stroke([[288, 158], [312, 178]], 5); p.stroke([[312, 158], [288, 178]], 5);
    p.stroke([[190, 268], [404, 318]], 6); p.ell(270, 300, 26, 22, INK, 0); // eye patch
  },
  robot: (p, o) => {
    bodyFront(p, ROBOT, { mode: "stand", expr: "neutral", blink: false, light: LIGHT, seed: 2 });
    const pts: [number, number][] = [];
    for (let i = 0; i <= 64; i++) { const t = (i / 64) * Math.PI * 2, c = Math.cos(t), s = Math.sin(t); pts.push([300 + 132 * Math.sign(c) * Math.abs(c) ** 0.35, 305 + 120 * Math.sign(s) * Math.abs(s) ** 0.35]); }
    p.shadedFill(pts, "#c8d0d8", "#8f9aa8", LIGHT, 130); p.poly(pts, null, 12);
    p.stroke([[300, 186], [300, 120]], 8); p.ell(300, 112, 18, 18, "#e2453c", 7);
    for (const x of [-48, 48]) { p.ell(300 + x, 290, 26, 26, "#16303a", 7); p.ell(300 + x, 290, 15, 15, o.mouth ? "#ffffff" : "#5ff0ff", 0); }
    p.poly([[244, 352], [356, 352], [356, 386], [244, 386]], o.mouth ? "#5ff0ff" : "#3a4652", 7);
    for (const x of [266, 288, 310, 332]) p.stroke([[x, 356], [x, 382]], 4, "#16303a");
  },
  astro: (p, o) => {
    bodyFront(p, ASTRO, { mode: "stand", expr: o.expr as never, mouth: o.mouth, blink: o.blink, wave: 0.8, light: LIGHT, seed: 33 });
    p.ell(300, 430, 118, 26, "#9aa0a8", 9);                                   // collar ring
    p.g.save(); p.g.globalAlpha = 0.22; p.ell(300, 300, 158, 150, "#bfe3ff", 0); p.g.restore();
    p.ell(300, 300, 158, 150, null, 11);                                       // bubble helmet
    p.arc(300, 300, 132, 124, 200, 250, 12, "#ffffff");                        // glint
    p.poly([[380, 540], [430, 540], [430, 600], [380, 600]], "#e2453c", 7);   // chest pack
  },
  villain: (p, o) => {
    p.poly([[205, 440], [395, 440], [470, 940], [130, 940]], "#3a1430", 11);  // cape, behind the body
    p.poly([[235, 470], [365, 470], [420, 920], [180, 920]], "#9d1f3a", 0);
    bodyFront(p, VILLAIN, { mode: "stand", expr: o.expr as never, mouth: o.mouth, blink: o.blink, light: LIGHT, seed: 47 });
    p.poly([[205, 440], [250, 400], [300, 440], [350, 400], [395, 440], [300, 470]], "#3a1430", 9); // collar
  },
};

// ---------------- meshes ----------------
const SU = 0.00216 * 0.85; // metres per design unit (1000 units ~ 1.84 m)
const BODY = (() => { const g = new THREE.PlaneGeometry(600 * SU, 1000 * SU); g.translate(0, (975 - 500) * SU, 0); return g; })();
const QUAD = new THREE.PlaneGeometry(1, 1);
const blank = (() => { const c = document.createElement("canvas"); c.width = c.height = 2; return new THREE.CanvasTexture(c); })();
const tier = (d: number): [number, number, number] => d < 2.2 ? [1800, 3000, 3.0] : d < 4.5 ? [1080, 1800, 1.8] : [600, 1000, 1.0];

class Card {
  mesh: THREE.Mesh; mat: THREE.MeshLambertMaterial; r: Req | null = null;
  constructor(parent: THREE.Object3D) {
    this.mat = cardShade(new THREE.MeshLambertMaterial({ map: blank, alphaTest: 0.5, side: THREE.DoubleSide }));
    this.mesh = new THREE.Mesh(BODY, this.mat);
    this.mesh.onBeforeRender = (r) => { const rt = r.getRenderTarget(); CARD_K.uPx.value = (rt ? rt.height : r.domElement.height) / 1920; };
    this.mesh.receiveShadow = true; this.mesh.renderOrder = 1; this.mesh.layers.set(NOINK);
    parent.add(this.mesh);
  }
}
class FxCard {
  mesh: THREE.Mesh; mat: THREE.MeshBasicMaterial; blob: THREE.MeshBasicMaterial; r: Req | null = null; isBlob = false;
  constructor(parent: THREE.Object3D) {
    this.mat = new THREE.MeshBasicMaterial({ map: blank, transparent: true, depthWrite: false, side: THREE.DoubleSide });
    this.blob = blobMaterial(blank);
    this.mesh = new THREE.Mesh(QUAD, this.mat); this.mesh.layers.set(NOINK);
    parent.add(this.mesh);
  }
}

const CAST: Who[] = ["maya", "hype", "doc", "pirate", "robot", "astro", "villain"];

export class Cast {
  root = new THREE.Group();
  private pool = new Pool();
  private cards = new Map<Who, Card>();
  private shadows = new Map<Who, FxCard>();
  private fx: FxCard[] = [];
  constructor() {
    for (const w of CAST) { this.cards.set(w, new Card(this.root)); if (w !== "maya" && w !== "astro") this.shadows.set(w, new FxCard(this.root)); }
    for (let i = 0; i < 14; i++) this.fx.push(new FxCard(this.root));
  }

  update(f: number, cam: THREE.Camera) {
    const cp = cam.position;
    const used: { card: FxCard; req: Req; blob: boolean }[] = [];
    let fi = 0;
    const fxAt = (key: string, cw: number, ch: number, draw: (p: Pen) => void, pos: V3, w: number, h: number, flat = false) => {
      const card = this.fx[fi++]; if (!card) return;
      card.mesh.visible = true; card.mesh.position.set(...pos); card.mesh.scale.set(w, h, 1);
      if (flat) card.mesh.rotation.set(-Math.PI / 2, 0, 0); else { card.mesh.rotation.set(0, Math.atan2(cp.x - pos[0], cp.z - pos[2]), 0); }
      used.push({ card, req: this.pool.req(key, cw, ch, 1, draw), blob: flat });
    };
    for (const c of this.fx) c.mesh.visible = false;

    const live: { who: Who; card: Card }[] = [];
    for (const who of CAST) {
      const card = this.cards.get(who)!, s = presence(who, f);
      const sh = this.shadows.get(who);
      card.mesh.visible = s > 0.01;
      if (sh) sh.mesh.visible = false;
      if (!card.mesh.visible) continue;
      const base = SPOT[who];
      const bob = who === "astro" ? 0.07 * Math.sin(f / 11) : 0;
      card.mesh.position.set(base[0], base[1] + bob, base[2]);
      card.mesh.rotation.set(0, Math.atan2(cp.x - base[0], cp.z - base[2]), who === "astro" ? 0.12 * Math.sin(f / 17) : 0);
      card.mesh.scale.setScalar(s);
      const d = cp.distanceTo(card.mesh.position);
      const [w, h, k] = tier(d);
      const o: Opts = { expr: exprAt(who, f), mouth: talking(who, f) ? (who === "hype" ? "laugh" : "grin") : undefined, blink: blinkAt(who, f), f };
      const key = `${who}|${o.expr}|${o.mouth ?? "-"}|${o.blink ? 1 : 0}`;
      card.r = this.pool.req(key, w, h, k, (p) => drawers[who](p, o));
      live.push({ who, card });
      if (sh) { // tight contact shadow under the feet
        sh.mesh.visible = true; sh.mesh.position.set(base[0], 0.004, base[2]); sh.mesh.rotation.set(-Math.PI / 2, 0, 0); sh.mesh.scale.set(0.75 * s, 0.38 * s, 1);
        used.push({ card: sh, req: this.pool.req("contact", 128, 128, 1, (p) => fxContact(p, "#9c8fa4")), blob: true });
      }
    }
    // pop bursts / vanish puffs
    for (const ev of pops()) {
      const n = f - ev.f;
      if (n < 0 || n >= 10) continue;
      const b = SPOT[ev.who], hy = ev.who === "astro" ? b[1] + 1.2 : 1.0;
      const t = Math.round((n / 10) * 12) / 12;
      if (ev.out) fxAt(`puff${t}`, 300, 300, (p) => fxPuff(p, t), [b[0], hy, b[2] + 0.05], 1.4, 1.4);
      else fxAt(`burst${t}`, 500, 500, (p) => fxBurst(p, t, "#fff3b0", 12, 40, 240), [b[0], hy, b[2] - 0.05], 1.9, 1.9);
    }
    // music notes streaming out of the laptop
    if (notesOn(f)) for (let i = 0; i < 7; i++) {
      const t = ((f * 0.018 + i / 7) % 1), ang = i * 2.39;
      const pos: V3 = [0.25 + Math.cos(ang) * 1.6 * t, 0.95 + 1.1 * t + 0.08 * Math.sin(f / 5 + i), -1.3 + Math.sin(ang) * 0.9 * t + 0.6 * t];
      const sz = 0.22 * Math.min(1, t * 4) * (1 - t * 0.3);
      fxAt(`note${i % 3}`, 300, 300, (p) => fxNote(p, i % 3, ["#ffd166", "#ff7aa2", "#7ae0ff"][i % 3]), pos, sz, sz);
    }

    this.pool.flush();
    for (const { card } of live) { const t = card.r?.tex; if (t) card.mat.map = t; }
    for (const u of used) {
      const t = u.req.tex; if (!t) continue;
      if (u.blob) { if (t.generateMipmaps) { t.generateMipmaps = false; t.minFilter = THREE.LinearFilter; t.needsUpdate = true; } u.card.blob.map = t; u.card.mesh.material = u.card.blob; u.card.mesh.renderOrder = 0.5; }
      else { u.card.mat.map = t; u.card.mesh.material = u.card.mat; u.card.mesh.renderOrder = 2; }
    }
  }
}
