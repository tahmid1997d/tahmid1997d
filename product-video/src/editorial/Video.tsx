import React from "react";
import { AbsoluteFill, Audio, Sequence, staticFile, useVideoConfig } from "remotion";
import { TransitionSeries, springTiming } from "@remotion/transitions";
import { wipe } from "@remotion/transitions/wipe";
import { fade } from "@remotion/transitions/fade";
import { slide } from "@remotion/transitions/slide";
import { theme } from "../theme";
import { Grain, Vignette } from "./parts";
import { CableCar, DetailOpen, Editorial, HangerCTA } from "./scenes";

export const ED = { open: 105, cable: 255, editorial: 165, cta: 135 };
export const ED_T = 20;
export const ED_TOTAL = Object.values(ED).reduce((a, b) => a + b, 0) - ED_T * 3;
const timing = springTiming({ config: { damping: 200 }, durationInFrames: ED_T, durationRestThreshold: 0.001 });

export const EditorialVideo: React.FC = () => {
  const { fps } = useVideoConfig();
  const cut1 = ED.open - ED_T, cut2 = cut1 + ED.cable - ED_T, cut3 = cut2 + ED.editorial - ED_T;
  return (
    <AbsoluteFill style={{ background: theme.editorial.bgTop }}>
      <TransitionSeries>
        <TransitionSeries.Sequence durationInFrames={ED.open}><DetailOpen /></TransitionSeries.Sequence>
        <TransitionSeries.Transition presentation={wipe({ direction: "from-bottom" })} timing={timing} />
        <TransitionSeries.Sequence durationInFrames={ED.cable}><CableCar /></TransitionSeries.Sequence>
        <TransitionSeries.Transition presentation={fade()} timing={timing} />
        <TransitionSeries.Sequence durationInFrames={ED.editorial}><Editorial /></TransitionSeries.Sequence>
        <TransitionSeries.Transition presentation={slide({ direction: "from-bottom" })} timing={timing} />
        <TransitionSeries.Sequence durationInFrames={ED.cta}><HangerCTA /></TransitionSeries.Sequence>
      </TransitionSeries>
      <Grain />
      <Vignette />
      <Audio src={staticFile("sfx/music.wav")} volume={0.55} />
      {[cut1, cut2, cut3].map((c, i) => (
        <Sequence key={i} from={c - 6} durationInFrames={Math.round(fps * 0.7)}><Audio src={staticFile("sfx/whoosh.wav")} volume={0.45} /></Sequence>
      ))}
      {/* gondolas arriving */}
      {[0, 1, 2].map((i) => (
        <Sequence key={`g${i}`} from={cut1 + 20 + i * 9} durationInFrames={Math.round(fps * 0.7)}><Audio src={staticFile("sfx/whoosh.wav")} volume={0.25} /></Sequence>
      ))}
      <Sequence from={cut3 + 36}><Audio src={staticFile("sfx/chime.wav")} volume={0.4} /></Sequence>
    </AbsoluteFill>
  );
};
