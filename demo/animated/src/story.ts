// Story timeline for the reels-voice-studio animated demo. Everything is timed from timeline.json, which
// make_audio.py writes from the real voiceover (line starts/ends, word timings, per-frame voice envelope).
// Camera grammar from the style reference: hard cuts only on big jumps, otherwise ease-out glides; every hold creeps
// forward (no frozen holds); impact kicks flip sign every frame and decay over 7 frames; 4-5 deg dutch rolls for drama.
import TL from "./timeline.json";

export const FPS = 30;
export const TOTAL: number = TL.frames;
export type V3 = [number, number, number];
const F = (s: number) => Math.round(s * FPS);

type Line = { start: number; end: number; speaker: string; text: string; words: { w: string; s: number; e: number }[] };
export const LINES = (TL.lines as Line[]).map((l) => ({ ...l, a: F(l.start), b: F(l.end) }));
export const ENV: number[] = TL.env;
const La = (i: number) => LINES[i].a;
const Lb = (i: number) => LINES[i].b;
/** frame of the first word in line i starting with `w` */
export const W = (i: number, w: string) => {
  const hit = LINES[i].words.find((x) => x.w.toLowerCase().replace(/[^a-z0-9']/g, "").startsWith(w.toLowerCase()));
  return hit ? F(hit.s) : La(i);
};
/** caption word showing at frame f (hard swap per word) */
export const wordAt = (f: number) => {
  const t = f / FPS;
  for (const l of LINES) for (const w of l.words) if (t >= w.s && t < w.e) return w.w.replace(/[.,!?]+$/, "");
  return null;
};
export const speakingAt = (f: number) => LINES.find((l) => f >= l.a && f <= l.b)?.speaker ?? null;

export const clamp01 = (x: number) => Math.max(0, Math.min(1, x));
export const smooth = (t: number) => { t = clamp01(t); return t * t * t * (t * (t * 6 - 15) + 10); };
const easeOut = (t: number) => 1 - (1 - clamp01(t)) ** 3;
const lerp = (a: number, b: number, t: number) => a + (b - a) * t;
const lerp3 = (a: V3, b: V3, t: number): V3 => [lerp(a[0], b[0], t), lerp(a[1], b[1], t), lerp(a[2], b[2], t)];

// ---------------- staging (metres; floor y = 0, back wall z = -3) ----------------
export const SPOT = {
  maya: [0, 0.58, -1.95] as V3,   // seated card origin (soles) behind the desk
  hype: [0.55, 0, -0.5] as V3,
  doc: [-0.6, 0, -0.45] as V3,
  pirate: [-0.55, 0, 0.2] as V3,
  robot: [0.6, 0, 0.3] as V3,
  astro: [-0.8, 0.45, -1.55] as V3, // floats by the window
  villain: [0.15, 0, 1.3] as V3,
};
const HEAD = 1.22;            // standing head-centre height (scaled card)
const MAYA_HEAD: V3 = [0, 1.31, -1.95];
const head = (p: V3, dy = 0): V3 => [p[0], p[1] + HEAD + dy, p[2]];

// ---------------- cameras ----------------
export type Cam = { pos: V3; look: V3; fov: number; roll?: number };
type Key = { f: number; cam: Cam; glide?: number; orbit?: boolean; cInf: number; focus: V3 };
const KEYS: Key[] = [
  { f: 0, cam: { pos: [0.3, 1.5, 2.6], look: [0, 1.12, -1.6], fov: 42 }, cInf: 3, focus: MAYA_HEAD },
  { f: La(1), cam: { pos: [0.14, 1.36, 0.55], look: [0, 1.22, -1.95], fov: 36 }, cInf: 12, focus: MAYA_HEAD },
  { f: La(2) - 3, glide: 10, cam: { pos: [0.3, 1.38, 1.95], look: [0.3, 1.12, -1.2], fov: 42 }, cInf: 7, focus: head(SPOT.hype) },
  { f: La(3), cam: { pos: [-0.22, 1.36, 0.45], look: [-0.04, 1.22, -1.95], fov: 36 }, cInf: 13, focus: MAYA_HEAD },
  { f: La(4) - 3, glide: 14, cam: { pos: [-0.3, 1.38, 1.95], look: [-0.3, 1.12, -1.2], fov: 42 }, cInf: 7, focus: head(SPOT.doc) },
  { f: La(5), cam: { pos: [0.28, 1.36, 0.45], look: [0.05, 1.22, -1.95], fov: 36 }, cInf: 13, focus: MAYA_HEAD },
  { f: La(6), cam: { pos: [-0.35, 1.38, 2.45], look: [-0.38, 1.08, -0.8], fov: 42 }, cInf: 5, focus: head(SPOT.pirate) },
  { f: La(7) - 2, glide: 12, cam: { pos: [0.4, 1.38, 2.45], look: [0.42, 1.08, -0.8], fov: 42 }, cInf: 5, focus: head(SPOT.robot) },
  { f: La(8) - 2, glide: 14, cam: { pos: [-1.15, 1.6, 0.9], look: [-0.76, 1.62, -1.55], fov: 42 }, cInf: 6, focus: head(SPOT.astro) },
  { f: La(9), cam: { pos: [0.05, 1.34, 0.05], look: [0, 1.28, -1.95], fov: 34, roll: 4.5 }, cInf: 14, focus: MAYA_HEAD },
  { f: La(10), cam: { pos: [-1.1, 1.4, 2.4], look: [0.05, 1.05, -0.9], fov: 44 }, cInf: 4, focus: [0, 0.95, -1.25] },
  { f: La(10) + 1, glide: Lb(10) - La(10), orbit: true, cam: { pos: [1.1, 1.4, 2.4], look: [0.05, 1.05, -0.9], fov: 44 }, cInf: 4, focus: [0, 0.95, -1.25] },
  { f: La(11), cam: { pos: [0.02, 1.3, 3.75], look: [0.16, 1.08, 1.3], fov: 40, roll: -4.5 }, cInf: 12, focus: head(SPOT.villain) },
];
/** impact kicks: [frame, amplitude in metres of look-target offset] */
const KICKS: [number, number][] = [[La(2) + 1, 0.05], [W(3, "calm"), 0.03], [La(6) + 1, 0.035], [La(7) + 1, 0.03], [La(11) + 2, 0.04]];
export const FLASH_AT = La(1);

const creep = (c: Cam, frames: number, rate = 0.0022, cap = 0.22): Cam => {
  const k = 1 - Math.min(cap, rate * frames);
  return { ...c, pos: lerp3(c.look, c.pos, k) };
};

export const camAt = (f: number): Cam & { cInf: number; focus: V3 } => {
  let i = 0;
  while (i + 1 < KEYS.length && KEYS[i + 1].f <= f) i++;
  const k = KEYS[i];
  let cam = creep(k.cam, f - k.f, k.cInf >= 12 ? 0.0028 : 0.0018, i === KEYS.length - 1 ? 0.4 : 0.22); // last shot keeps creeping to the end
  let cInf = k.cInf;
  if (k.glide && i > 0 && f < k.f + k.glide) {
    const p = KEYS[i - 1], from = creep(p.cam, k.f - p.f), t = k.orbit ? smooth((f - k.f) / k.glide) : easeOut((f - k.f) / k.glide);
    cam = { pos: lerp3(from.pos, k.cam.pos, t), look: lerp3(from.look, k.cam.look, t), fov: lerp(from.fov, k.cam.fov, t), roll: lerp(from.roll ?? 0, k.cam.roll ?? 0, t) };
    if (k.orbit) cam.pos = [cam.pos[0], cam.pos[1], cam.pos[2] + 0.55 * Math.sin(Math.PI * t)]; // arc, not a straight dolly
    cInf = lerp(p.cInf, k.cInf, t);
  }
  let dx = 0, dy = 0;
  for (const [kf, amp] of KICKS) {
    const n = f - kf;
    if (n >= 0 && n < 7) { const s = (n % 2 ? -1 : 1) * amp * (1 - n / 7); dx += s; dy += 0.6 * s; }
  }
  return { ...cam, look: [cam.look[0] + dx, cam.look[1] + dy, cam.look[2]], cInf, focus: k.focus };
};

// ---------------- light ----------------
/** 0 = warm lamp-lit room, 1 = night-blue (the explanation and the ending) */
export const blueAt = (f: number) => smooth((f - La(9)) / 12);

// ---------------- cast state ----------------
export type Who = "maya" | "hype" | "doc" | "pirate" | "robot" | "astro" | "villain";
const ENTER: Record<Exclude<Who, "maya">, number> = {
  hype: La(2) - 4, doc: La(4) - 4, pirate: La(6) - 4, robot: La(7) - 4, astro: La(8) - 4, villain: La(11) - 4,
};
const LEAVE: Partial<Record<Who, number>> = { hype: W(3, "calm") };
const SPEAKER: Record<string, Who> = { HYPE: "hype", DOC: "doc", PIRATE: "pirate", ROBOT: "robot", ASTRO: "astro", VILLAIN: "villain" };
const POP = [0, 0.55, 1.18, 1.06, 0.97, 1.0];

/** scale 0..1 (pop-in overshoot / pop-out shrink), or 0 when absent */
export const presence = (who: Who, f: number) => {
  if (who === "maya") return 1;
  const a = ENTER[who], z = LEAVE[who];
  if (f < a) return 0;
  if (z !== undefined && f >= z) return f < z + 4 ? 1 - (f - z + 1) / 5 : 0;
  return POP[Math.min(POP.length - 1, f - a)];
};
export const pops = (): { who: Who; f: number; out?: boolean }[] => [
  ...Object.entries(ENTER).map(([who, f]) => ({ who: who as Who, f })),
  ...Object.entries(LEAVE).map(([who, f]) => ({ who: who as Who, f: f as number, out: true })),
];

export type Expr = "neutral" | "stern" | "grin" | "laugh" | "whistle" | "nervous" | "shock" | "relief" | "relief_open" | "dazed"
  | "pained" | "smile" | "smile_closed" | "lick";
const MAYA: [number, Expr][] = [
  [0, "smile"], [La(1), "smile_closed"], [La(2) + 1, "shock"], [La(3), "pained"], [La(4) + 2, "neutral"], [W(4, "out"), "stern"],
  [La(5), "stern"], [W(5, "weirder"), "grin"], [La(6) + 2, "laugh"], [La(7) + 2, "grin"], [La(8) + 2, "relief_open"],
  [La(9), "shock"], [La(10) + 6, "relief"], [La(11) + 3, "nervous"],
];
const BASE: Record<Exclude<Who, "maya">, Expr> = { hype: "laugh", doc: "neutral", pirate: "grin", robot: "neutral", astro: "smile", villain: "smile" };
export const exprAt = (who: Who, f: number): Expr => {
  if (who === "maya") { let e: Expr = "smile"; for (const [k, x] of MAYA) if (f >= k) e = x; return e; }
  if (f >= La(9) && f < La(10) + 6 && who !== "villain") return "shock"; // everyone reacts to "Wait."
  return BASE[who];
};
/** open mouth while this character's own line is audible (two-frame flaps on the voice envelope) */
export const talking = (who: Who, f: number) => {
  const s = speakingAt(f);
  return !!s && SPEAKER[s] === who && (ENV[f] ?? 0) > 0.28 && ((f >> 1) & 1) === 0;
};
export const blinkAt = (who: Who, f: number) => {
  const seed = { maya: 3, hype: 11, doc: 23, pirate: 31, robot: 0, astro: 41, villain: 53 }[who];
  const period = 40 + (seed % 5) * 9;
  return who !== "robot" && (f + seed * 7) % period < 4;
};
/** music-note stream out of the laptop during the explanation */
export const notesOn = (f: number) => f >= La(10) && f < Lb(10) + 10;
