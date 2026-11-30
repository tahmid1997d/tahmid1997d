import React from "react";
import { AbsoluteFill, Img, interpolate, spring, staticFile, useCurrentFrame, useVideoConfig } from "remotion";
import { clamp, theme } from "../theme";
import { Gondola, TrackIn, WarmBg } from "./parts";
import { KenBurns } from "../components";

const E = theme.editorial;

/* 1 — Cinematic detail open: close-up drifting sideways like a passing camera. */
export const DetailOpen: React.FC = () => {
  const frame = useCurrentFrame();
  const { durationInFrames } = useVideoConfig();
  const drift = interpolate(frame, [0, durationInFrames], [70, -70], { ...clamp, easing: theme.ease.inOut });
  const blur = interpolate(frame, [0, 14], [10, 0], { ...clamp, easing: theme.ease.out });
  const bar = interpolate(frame, [0, 20], [0, 1], { ...clamp, easing: theme.ease.out });
  return (
    <AbsoluteFill style={{ background: E.ink }}>
      <AbsoluteFill style={{ transform: `translateX(${drift}px) scale(1.16)`, filter: `blur(${blur}px) saturate(0.95) sepia(0.12)` }}>
        <KenBurns src="zipper.jpg" from={1.05} to={1.18} panY={-30} origin="62% 72%" />
      </AbsoluteFill>
      {/* letterbox bars = cinematic, warm-tinted */}
      <div style={{ position: "absolute", left: 0, right: 0, top: 0, height: 150 * bar, background: E.ink }} />
      <div style={{ position: "absolute", left: 0, right: 0, bottom: 0, height: 150 * bar, background: E.ink }} />
      <AbsoluteFill style={{ background: "linear-gradient(180deg, transparent 45%, rgba(40,26,16,0.75) 100%)" }} />
      <div style={{ position: "absolute", left: 0, right: 0, bottom: 330 }}>
        <TrackIn text="HANDMADE · QUILTED" delay={14} size={38} color={E.cream} spacing={0.4} />
        <div style={{ height: 18 }} />
        <TrackIn text="ছোট ছোট যত্নে তৈরি" delay={24} size={64} color={E.cream} weight={700} spacing={0.02} />
      </div>
    </AbsoluteFill>
  );
};

/* 2 — Cable car: products ride in on a cable, swing, settle, ride out. */
const LINE = { x0: -40, y0: 640, x1: 1120, y1: 790 };
const lineY = (x: number) => LINE.y0 + ((x - LINE.x0) / (LINE.x1 - LINE.x0)) * (LINE.y1 - LINE.y0);
const cars = [
  { src: "cut/bag_side.png", x: 188, pw: 290 },
  { src: "cut/scrunchie.png", x: 540, pw: 250 },
  { src: "cut/bag_tall.png", x: 892, pw: 296 },
];

export const CableCar: React.FC = () => {
  const frame = useCurrentFrame();
  const { fps, durationInFrames } = useVideoConfig();
  const draw = interpolate(frame, [0, 24], [0, 1], { ...clamp, easing: theme.ease.out });
  const len = Math.hypot(LINE.x1 - LINE.x0, LINE.y1 - LINE.y0);
  return (
    <AbsoluteFill>
      <WarmBg />
      <svg width={1080} height={1920} style={{ position: "absolute" }}>
        <line x1={LINE.x0} y1={LINE.y0} x2={LINE.x1} y2={LINE.y1} stroke={E.ink} strokeWidth={5} strokeLinecap="round"
          strokeDasharray={len} strokeDashoffset={len * (1 - draw)} />
      </svg>
      {cars.map((c, i) => {
        const pos = (f: number) => {
          const pin = spring({ frame: f - 14 - i * 9, fps, config: { damping: 16, stiffness: 55, mass: 1.1 } });
          const out = interpolate(f, [durationInFrames - 34 + i * 5, durationInFrames - 8 + i * 3], [0, 1], { ...clamp, easing: theme.ease.in });
          return c.x + (1 - pin) * 1250 - out * 1500;
        };
        const x = pos(frame);
        const vel = x - pos(frame - 1);
        const angle = Math.max(-14, Math.min(14, vel * 0.55)) + Math.sin((frame + i * 17) / 24) * 1.4;
        return (
          <div key={i} style={{ position: "absolute", left: x, top: lineY(x) - 22 }}>
            <Gondola src={c.src} w={312} productW={c.pw} angle={angle} />
          </div>
        );
      })}
      <div style={{ position: "absolute", left: 60, right: 60, top: 1330, opacity: interpolate(frame, [durationInFrames - 22, durationInFrames - 8], [1, 0], clamp) }}>
        <TrackIn text="QUILTED POUCH" delay={50} size={78} weight={600} spacing={0.08} />
        <div style={{ height: 26 }} />
        <TrackIn text="সৌন্দর্য যা প্রতিদিন" delay={62} size={46} weight={600} color={E.inkDim} spacing={0.02} />
        <div style={{ height: 6 }} />
        <TrackIn text="আপনার সঙ্গে থাকে" delay={68} size={46} weight={600} color={E.inkDim} spacing={0.02} />
      </div>
    </AbsoluteFill>
  );
};

/* 3 — Editorial hero: arched frame (echoes the cage) + feature call-outs. */
const notes = [
  { t: "হার্ট চার্ম জিপার", side: "L", y: 560, ty: 520 },
  { t: "নরম কুইল্টিং", side: "R", y: 780, ty: 760 },
  { t: "হ্যান্ডেল লুপ", side: "L", y: 980, ty: 1010 },
];

export const Editorial: React.FC = () => {
  const frame = useCurrentFrame();
  const { fps, durationInFrames } = useVideoConfig();
  const p = spring({ frame, fps, config: theme.spring.smooth });
  const exit = interpolate(frame, [durationInFrames - 16, durationInFrames - 4], [0, 1], { ...clamp, easing: theme.ease.in });
  return (
    <AbsoluteFill>
      <WarmBg />
      <div style={{ position: "absolute", left: 230, top: 330, width: 620, height: 940, borderRadius: "310px 310px 28px 28px",
        overflow: "hidden", border: `6px solid ${E.cream}`, boxShadow: `0 50px 90px -30px ${E.shadow}`,
        opacity: p * (1 - exit), transform: `translateY(${interpolate(p, [0, 1], [90, 0]) - exit * 40}px) scale(${interpolate(p, [0, 1], [0.9, 1])})` }}>
        <AbsoluteFill style={{ filter: "sepia(0.1)" }}>
          <KenBurns src="pair.jpg" from={1.12} to={1.0} panY={-20} origin="50% 62%" />
        </AbsoluteFill>
      </div>
      {notes.map((n, i) => {
        const q = spring({ frame: frame - 26 - i * 10, fps, config: theme.spring.smooth });
        const L = n.side === "L";
        return (
          <div key={i} style={{ position: "absolute", top: n.ty, [L ? "left" : "right"]: 40, opacity: q * (1 - exit),
            transform: `translateX(${(L ? -1 : 1) * interpolate(q, [0, 1], [30, 0])}px)`, display: "flex", flexDirection: L ? "row" : "row-reverse", alignItems: "center", gap: 14 }}>
            <div style={{ fontFamily: theme.fonts.display, fontWeight: 600, fontSize: 38, color: E.ink, background: E.cream,
              padding: "12px 22px 8px", borderRadius: 999, boxShadow: `0 12px 24px -12px ${E.shadow}` }}>{n.t}</div>
            <div style={{ width: 120 * q, height: 3, background: E.ink, borderRadius: 2 }} />
            <div style={{ width: 16, height: 16, borderRadius: "50%", background: E.gold, border: `3px solid ${E.cream}`, transform: `scale(${q})` }} />
          </div>
        );
      })}
      <div style={{ position: "absolute", left: 0, right: 0, top: 1360, opacity: 1 - exit }}>
        <TrackIn text="EVERYDAY ESSENTIALS" delay={40} size={36} spacing={0.36} color={E.inkDim} />
        <div style={{ height: 16 }} />
        <TrackIn text="সব দরকারি জিনিস এক জায়গায়" delay={48} size={58} weight={700} spacing={0.01} />
      </div>
    </AbsoluteFill>
  );
};

/* 4 — CTA: single hanger swings in from above, settles. */
export const HangerCTA: React.FC = () => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const drop = spring({ frame, fps, config: { damping: 12, stiffness: 70, mass: 1 } });
  const swing = Math.exp(-frame / 28) * Math.sin(frame / 5) * 9 + Math.sin(frame / 26) * 1.2;
  const cta = spring({ frame: frame - 34, fps, config: theme.spring.bouncy });
  const pulse = 1 + Math.sin(Math.max(0, frame - 60) / 9) * 0.018;
  return (
    <AbsoluteFill>
      <WarmBg />
      <div style={{ position: "absolute", left: 540, top: interpolate(drop, [0, 1], [-900, 0]) }}>
        <div style={{ position: "absolute", left: -2, top: 0, width: 4, height: 360, background: E.ink, borderRadius: 2,
          transformOrigin: "50% 0%", transform: `rotate(${swing}deg)` }} />
        <div style={{ position: "absolute", left: 0, top: 330, transformOrigin: "0px -330px", transform: `rotate(${swing}deg)` }}>
          <Gondola src="cut/bag_side.png" w={600} productW={500} angle={0} big />
        </div>
      </div>
      <div style={{ position: "absolute", left: 60, right: 60, top: 1260, display: "flex", flexDirection: "column", alignItems: "center" }}>
        <TrackIn text="আজই আপনারটা বেছে নিন" delay={18} size={64} weight={700} spacing={0.01} />
        <div style={{ marginTop: 50, padding: "26px 70px 20px", borderRadius: 999, background: E.ink, color: E.cream,
          fontFamily: theme.fonts.display, fontWeight: 700, fontSize: 56, letterSpacing: "0.02em",
          boxShadow: `0 0 50px ${E.gold}66, 0 24px 40px -18px ${E.shadow}`,
          opacity: cta, transform: `scale(${interpolate(cta, [0, 1], [0.6, 1]) * pulse}) translateY(${interpolate(cta, [0, 1], [30, 0])}px)` }}>
          এখনই অর্ডার করুন
        </div>
        <div style={{ height: 34 }} />
        <TrackIn text="ইনবক্সে মেসেজ দিন · হোম ডেলিভারি" delay={52} size={36} weight={600} color={E.inkDim} spacing={0.02} />
      </div>
    </AbsoluteFill>
  );
};
