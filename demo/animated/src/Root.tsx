import React from "react";
import { Composition } from "remotion";
import { Demo } from "./Demo";
import { TOTAL, FPS } from "./story";

export const Root: React.FC = () => (
  <Composition id="Demo" component={Demo} durationInFrames={TOTAL} fps={FPS} width={1080} height={1920} />
);
