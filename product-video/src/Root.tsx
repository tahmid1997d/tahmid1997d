import React from "react";
import { Composition } from "remotion";
import { ProductVideo, TOTAL } from "./Video";
import { EditorialVideo, ED_TOTAL } from "./editorial/Video";
import { Pouch3DAd, AD3D_TOTAL } from "./cozy/Pouch3DAd";

export const Root: React.FC = () => (
  <>
    <Composition id="QuiltedPouch" component={ProductVideo} durationInFrames={TOTAL} fps={30} width={1080} height={1920} />
    <Composition id="QuiltedPouchEditorial" component={EditorialVideo} durationInFrames={ED_TOTAL} fps={30} width={1080} height={1920} />
    <Composition id="CozyPouch3D" component={Pouch3DAd} durationInFrames={AD3D_TOTAL} fps={24} width={1080} height={1920} />
  </>
);
