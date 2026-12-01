// The demo short: one three.js world posed per frame from story.ts, post chain from the reference look
// (ink -> lens blur pre + main -> bloom (emissives only) -> PBR-Neutral tone map -> colour grade, MSAA 4), as in
// templates/bridge/Bridge.tsx of mromidev/claude-animated-shorts (MIT). One-word captions are a DOM overlay.
import React, { useEffect, useMemo } from "react";
import * as THREE from "three";
import { AbsoluteFill, getInputProps, useCurrentFrame } from "remotion";
import { ThreeCanvas } from "@remotion/three";
import { useFrame, useThree } from "@react-three/fiber";
import { BlendFunction, BloomEffect, EffectComposer, EffectPass, RenderPass, ToneMappingEffect, ToneMappingMode } from "postprocessing";
import { World } from "./world";
import { Cast } from "./cast";
import { InkPass, noInkFallback } from "./look/ink";
import { LensBlur } from "./look/lensblur";
import { GradeEffect, GRADES } from "./look/grade";
import { camAt, FLASH_AT, wordAt, blueAt } from "./story";

type Toggles = { ink: boolean; lens: boolean; bloom: boolean; grade: boolean; captions: boolean; composer: boolean };
const toggles = (): Toggles => ({ ink: true, lens: true, bloom: true, grade: true, captions: true, composer: true, ...((getInputProps() as { post?: Partial<Toggles> }).post ?? {}) });

const makeBloom = () => {
  const b = new BloomEffect({ blendFunction: BlendFunction.ADD, intensity: 0.55, luminanceThreshold: 1.0, luminanceSmoothing: 0.2, mipmapBlur: true, levels: 6, radius: 0.6 });
  const mip = b.mipmapBlurPass, setSize = mip.setSize.bind(mip);
  mip.setSize = (w: number, h: number) => setSize(Math.round((1920 * w) / Math.max(h, 1)), 1920);
  return b;
};

const fwd = new THREE.Vector3(), fpt = new THREE.Vector3();

const Inner: React.FC = () => {
  const f = useCurrentFrame();
  const { camera, scene } = useThree();
  const world = useMemo(() => new World(), []);
  const cast = useMemo(() => new Cast(), []);
  const on = useMemo(toggles, []);
  const fx = useMemo(() => ({
    ink: new InkPass(scene, camera as THREE.PerspectiveCamera),
    lens: new LensBlur({ maxCoC: 24, nearScale: 1.2 }),
    bloom: makeBloom(),
    tone: new ToneMappingEffect({ mode: ToneMappingMode.NEUTRAL }),
    grade: new GradeEffect(GRADES.golden, 0.9),
  }), [camera, scene]);
  useEffect(() => () => fx.ink.dispose(), [fx]);
  // Our own synchronous composer (the @react-three/postprocessing one is created a tick late, which leaves Remotion's
  // single-advance stills blank). Pass order as the reference look: render -> ink -> lens pre -> lens main ->
  // [bloom + Neutral tone map + grade], MSAA 4, half-float buffers.
  const { gl } = useThree();
  const composer = useMemo(() => {
    const c = new EffectComposer(gl, { frameBufferType: THREE.HalfFloatType, multisampling: 4 });
    const cam = camera as THREE.PerspectiveCamera;
    c.addPass(new RenderPass(scene, cam));
    if (on.ink) c.addPass(fx.ink);
    if (on.lens) { c.addPass(new EffectPass(cam, fx.lens.pre)); c.addPass(new EffectPass(cam, fx.lens.main)); }
    c.addPass(new EffectPass(cam, ...[on.bloom ? fx.bloom : null, fx.tone, on.grade ? fx.grade : null].filter((e) => e !== null)));
    const v = new THREE.Vector2(); gl.getSize(v); c.setSize(v.x, v.y);
    return c;
  }, [gl, scene, camera, fx, on]);
  useEffect(() => () => composer.dispose(), [composer]);
  useFrame((_, dt) => { if (on.composer) composer.render(dt); }, on.composer ? 1 : 0);

  const cam = camera as THREE.PerspectiveCamera;
  const c = camAt(f);
  cam.position.set(...c.pos);
  cam.up.set(0, 1, 0);
  cam.lookAt(...c.look);
  if (c.roll) cam.rotateZ((c.roll * Math.PI) / 180);
  cam.fov = c.fov; cam.near = 0.05; cam.far = 60; cam.updateProjectionMatrix(); cam.updateMatrixWorld();
  world.update(f);
  cast.update(f, cam);
  noInkFallback(world.root);
  cam.getWorldDirection(fwd);
  fpt.set(...c.focus);
  fx.lens.focus = Math.max(0.3, fpt.sub(cam.position).dot(fwd));
  fx.lens.cInf = c.cInf;
  fx.grade.set(GRADES.golden, GRADES.day, blueAt(f)); // warm lamp-lit room -> night-blue explanation
  return (
    <>
      <primitive object={world.root} dispose={null} />
      <primitive object={cast.root} dispose={null} />
    </>
  );
};

const Caption: React.FC<{ word: string }> = ({ word }) => (
  <AbsoluteFill style={{ justifyContent: "flex-start", alignItems: "center", paddingTop: 1255 }}>
    <div style={{
      fontFamily: "Inter, 'Arial Rounded MT Bold', 'Arial Black', sans-serif", fontWeight: 900, fontSize: 92, color: "#ffffff",
      WebkitTextStroke: "9px #000000", paintOrder: "stroke fill", letterSpacing: "-0.5px", lineHeight: 1,
      textShadow: "0 5px 0 rgba(0,0,0,0.35)",
    }}>{word}</div>
  </AbsoluteFill>
);

export const Demo: React.FC = () => {
  const f = useCurrentFrame();
  const on = toggles();
  const flash = f >= FLASH_AT && f < FLASH_AT + 4 ? [0.9, 0.6, 0.35, 0.15][f - FLASH_AT] : 0;
  const word = on.captions ? wordAt(f) : null;
  return (
    <AbsoluteFill style={{ background: "#1b1035" }}>
      <ThreeCanvas width={1080} height={1920} shadows gl={{ antialias: false, stencil: false, toneMappingExposure: 1.0 }} camera={{ fov: 40, near: 0.05, far: 60 }}>
        <Inner />
      </ThreeCanvas>
      {flash > 0 && <AbsoluteFill style={{ background: "#ffffff", opacity: flash }} />}
      {word && <Caption word={word} />}
    </AbsoluteFill>
  );
};
