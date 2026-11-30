import React from "react";
import { Composition } from "remotion";
import { ProductVideo, TOTAL } from "./Video";

export const Root: React.FC = () => (
  <Composition id="QuiltedPouch" component={ProductVideo} durationInFrames={TOTAL} fps={30} width={1080} height={1920} />
);
