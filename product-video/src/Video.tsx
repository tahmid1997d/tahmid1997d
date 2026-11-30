import React from "react";
import { AbsoluteFill, Audio, Sequence, staticFile, useVideoConfig } from "remotion";
import { TransitionSeries, springTiming } from "@remotion/transitions";
import { slide } from "@remotion/transitions/slide";
import { fade } from "@remotion/transitions/fade";
import { wipe } from "@remotion/transitions/wipe";
import { Grade, Grain, Vignette } from "./components";
import { Hook } from "./scenes/Hook";
import { Beat } from "./scenes/Beat";
import { Outro } from "./scenes/Outro";
import { theme } from "./theme";

export const SCENES = { hook: 120, a: 135, b: 135, c: 135, outro: 150 };
export const TRANS = 16;
export const TOTAL = Object.values(SCENES).reduce((a, b) => a + b, 0) - TRANS * 4;

const timing = springTiming({ config: { damping: 200 }, durationInFrames: TRANS, durationRestThreshold: 0.001 });

export const ProductVideo: React.FC = () => {
  const { fps } = useVideoConfig();
  // cut points (where each new scene starts landing)
  const cuts = [SCENES.hook, SCENES.hook + SCENES.a, SCENES.hook + SCENES.a + SCENES.b,
    SCENES.hook + SCENES.a + SCENES.b + SCENES.c].map((c, i) => c - TRANS * (i + 1));
  return (
    <AbsoluteFill style={{ background: theme.colors.bg }}>
      <TransitionSeries>
        <TransitionSeries.Sequence durationInFrames={SCENES.hook}><Hook /></TransitionSeries.Sequence>
        <TransitionSeries.Transition presentation={slide({ direction: "from-right" })} timing={timing} />
        <TransitionSeries.Sequence durationInFrames={SCENES.a}>
          <Beat src="zipper.jpg" eyebrow="Little details" title="জিপারে ছোট্ট হার্ট চার্ম" highlight="হার্ট"
            sub="নরম কুইল্টিং · মজবুত জিপার · সাথে হ্যান্ডেল লুপ" from={1.14} to={1.02} panY={20} origin="50% 75%" />
        </TransitionSeries.Sequence>
        <TransitionSeries.Transition presentation={wipe({ direction: "from-bottom-left" })} timing={timing} />
        <TransitionSeries.Sequence durationInFrames={SCENES.b}>
          <Beat src="size.jpg" eyebrow="Perfect size" title="সব দরকারি জিনিস এক জায়গায়" highlight="এক"
            sub="লোশন, মেকআপ, স্কিনকেয়ার — সহজেই এঁটে যায়" from={1.0} to={1.1} panX={-20} origin="45% 60%" top />
        </TransitionSeries.Sequence>
        <TransitionSeries.Transition presentation={slide({ direction: "from-bottom" })} timing={timing} />
        <TransitionSeries.Sequence durationInFrames={SCENES.c}>
          <Beat src="scrunchie.jpg" eyebrow="Make it a set" title="সাথে ম্যাচিং লেস স্ক্রাঞ্চি" highlight="স্ক্রাঞ্চি"
            sub="একই ফ্লোরাল প্রিন্ট · উপহারের জন্য পারফেক্ট" from={1.12} to={1.0} panY={-20} origin="50% 70%" top />
        </TransitionSeries.Sequence>
        <TransitionSeries.Transition presentation={fade()} timing={timing} />
        <TransitionSeries.Sequence durationInFrames={SCENES.outro}><Outro /></TransitionSeries.Sequence>
      </TransitionSeries>

      <Grade />
      <Grain />
      <Vignette />

      <Audio src={staticFile("sfx/music.wav")} volume={0.55} />
      <Sequence from={6}><Audio src={staticFile("sfx/chime.wav")} volume={0.35} /></Sequence>
      {cuts.map((c, i) => (
        <Sequence key={i} from={c - 6} durationInFrames={Math.round(fps * 0.7)}>
          <Audio src={staticFile("sfx/whoosh.wav")} volume={0.5} />
        </Sequence>
      ))}
      <Sequence from={cuts[3] + TRANS + 45}><Audio src={staticFile("sfx/chime.wav")} volume={0.4} /></Sequence>
    </AbsoluteFill>
  );
};
