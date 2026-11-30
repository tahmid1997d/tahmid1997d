import React from "react";
import { AbsoluteFill } from "remotion";
import { CaptionCard, ExitWrap, KenBurns } from "../components";

export const Beat: React.FC<{ src: string; eyebrow: string; title: string; sub: string; highlight?: string;
  from?: number; to?: number; panX?: number; panY?: number; origin?: string; top?: boolean }> = (p) => (
  <AbsoluteFill>
    <KenBurns src={p.src} from={p.from} to={p.to} panX={p.panX} panY={p.panY} origin={p.origin} />
    <AbsoluteFill style={{ background: p.top ? "linear-gradient(0deg, transparent 50%, rgba(29,39,64,0.18) 100%)" : "linear-gradient(180deg, transparent 50%, rgba(29,39,64,0.25) 100%)" }} />
    <ExitWrap>
      <CaptionCard eyebrow={p.eyebrow} title={p.title} sub={p.sub} highlight={p.highlight} top={p.top} />
    </ExitWrap>
  </AbsoluteFill>
);
