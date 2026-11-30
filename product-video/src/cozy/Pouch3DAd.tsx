import React from "react";
import { AbsoluteFill, Audio, Img, OffthreadVideo, Sequence, interpolate, spring, staticFile, useCurrentFrame, useVideoConfig } from "remotion";
import { clamp, theme } from "../theme";

const C = theme.cozy;
export const CLIP = 120;      // rendered 3D frames (24 fps)
export const END = 66;        // end card
export const AD3D_TOTAL = CLIP + END;

const Grain: React.FC = () => {
  const frame = useCurrentFrame();
  const noise = `url("data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' width='220' height='220'%3E%3Cfilter id='n'%3E%3CfeTurbulence type='fractalNoise' baseFrequency='0.9' numOctaves='2'/%3E%3C/filter%3E%3Crect width='220' height='220' filter='url(%23n)' opacity='0.5'/%3E%3C/svg%3E")`;
  return <AbsoluteFill style={{ pointerEvents: "none", backgroundImage: noise, backgroundSize: "220px",
    backgroundPosition: `${(frame * 7) % 220}px ${(frame * 13) % 220}px`, opacity: 0.045, mixBlendMode: "multiply" }} />;
};

const Rise: React.FC<{ delay: number; children: React.ReactNode; dist?: number; style?: React.CSSProperties }> = ({ delay, children, dist = 30, style }) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const p = spring({ frame: frame - delay, fps, config: theme.spring.smooth });
  return <div style={{ opacity: p, transform: `translateY(${interpolate(p, [0, 1], [dist, 0])}px) scale(${interpolate(p, [0, 1], [0.96, 1])})`, ...style }}>{children}</div>;
};

/* Serif headline, word by word, one accent word in rose italic. */
const Headline: React.FC<{ lines: string[]; accent: string; delay: number; size: number }> = ({ lines, accent, delay, size }) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  let k = 0;
  return (
    <div style={{ fontFamily: C.serif, fontSize: size, lineHeight: 1.02, color: C.ink, textAlign: "center", letterSpacing: "-0.01em" }}>
      {lines.map((ln, li) => (
        <div key={li} style={{ display: "flex", justifyContent: "center", columnGap: 22 }}>
          {ln.split(" ").map((w, wi) => {
            const p = spring({ frame: frame - delay - (k++) * 3, fps, config: theme.spring.snappy });
            const isA = w.replace(/[^A-Za-z]/g, "") === accent;
            return <span key={wi} style={{ display: "inline-block", opacity: p, fontStyle: isA ? "italic" : "normal", color: isA ? C.rose : C.ink,
              transform: `translateY(${interpolate(p, [0, 1], [34, 0])}px)` }}>{w}</span>;
          })}
        </div>
      ))}
    </div>
  );
};

const Scene3D: React.FC = () => {
  const frame = useCurrentFrame();
  const { durationInFrames } = useVideoConfig();
  const out = interpolate(frame, [durationInFrames - 12, durationInFrames - 2], [0, 1], { ...clamp, easing: theme.ease.in });
  const logoP = interpolate(frame, [2, 20], [0, 1], { ...clamp, easing: theme.ease.out });
  return (
    <AbsoluteFill>
      <OffthreadVideo src={staticFile("3d/pouch3d.mp4")} style={{ width: "100%", height: "100%", objectFit: "cover" }} />
      {/* soft cream veil top & bottom for type */}
      <AbsoluteFill style={{ background: `linear-gradient(180deg, ${C.cream}E6 0%, ${C.cream}00 30%, ${C.cream}00 74%, ${C.cream}D9 100%)` }} />
      <AbsoluteFill style={{ opacity: 1 - out, transform: `translateY(${-24 * out}px)` }}>
        <div style={{ position: "absolute", top: 150, left: 0, right: 0, display: "flex", justifyContent: "center",
          opacity: logoP, transform: `translateY(${(1 - logoP) * -16}px)` }}>
          <Img src={staticFile("brand/logo.png")} style={{ width: 250 }} />
        </div>
        <div style={{ position: "absolute", top: 330, left: 40, right: 40 }}>
          <Headline lines={["Handmade with Love,", "Stitched with Care"]} accent="Love" delay={10} size={104} />
        </div>
        <div style={{ position: "absolute", bottom: 300, left: 0, right: 0, textAlign: "center" }}>
          <Rise delay={40}>
            <div style={{ fontFamily: C.sans, fontWeight: 500, fontSize: 34, letterSpacing: "0.32em", paddingLeft: "0.32em", color: C.leaf }}>
              QUILTED ZIPPER POUCH
            </div>
          </Rise>
          <Rise delay={48} dist={18}>
            <div style={{ marginTop: 14, fontFamily: C.serif, fontStyle: "italic", fontSize: 46, color: C.muted }}>Handmade in Michigan</div>
          </Rise>
        </div>
      </AbsoluteFill>
    </AbsoluteFill>
  );
};

const EndCard: React.FC = () => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const bg = interpolate(frame, [0, 14], [0, 1], { ...clamp, easing: theme.ease.out });
  const logo = spring({ frame: frame - 4, fps, config: theme.spring.smooth });
  const cta = spring({ frame: frame - 22, fps, config: theme.spring.bouncy });
  const pulse = 1 + Math.sin(Math.max(0, frame - 40) / 7) * 0.015;
  return (
    <AbsoluteFill>
      <AbsoluteFill style={{ filter: `blur(${18 * bg}px)`, transform: `scale(${1 + 0.06 * bg})` }}>
        <Img src={staticFile("3d/last.png")} style={{ width: "100%", height: "100%", objectFit: "cover" }} />
      </AbsoluteFill>
      <AbsoluteFill style={{ background: C.cream, opacity: 0.78 * bg }} />
      <AbsoluteFill style={{ alignItems: "center", justifyContent: "center", flexDirection: "column" }}>
        <div style={{ opacity: logo, transform: `scale(${interpolate(logo, [0, 1], [0.9, 1])}) translateY(${interpolate(logo, [0, 1], [30, 0])}px)` }}>
          <Img src={staticFile("brand/logo.png")} style={{ width: 640 }} />
        </div>
        <Rise delay={12} dist={20}>
          <div style={{ marginTop: 40, fontFamily: C.serif, fontStyle: "italic", fontSize: 56, color: C.ink, textAlign: "center", lineHeight: 1.15 }}>
            We sew little things<br />for the people you <span style={{ color: C.rose }}>love.</span>
          </div>
        </Rise>
        <div style={{ marginTop: 60, padding: "26px 64px", borderRadius: 999, background: C.rose, color: C.white, fontFamily: C.sans,
          fontWeight: 500, fontSize: 44, letterSpacing: "0.06em", boxShadow: `0 0 50px ${C.rose}55, 0 20px 40px -20px ${C.rose}`,
          opacity: cta, transform: `scale(${interpolate(cta, [0, 1], [0.7, 1]) * pulse})` }}>
          Shop now on Etsy
        </div>
        <Rise delay={34} dist={14}>
          <div style={{ marginTop: 28, fontFamily: C.sans, fontWeight: 500, fontSize: 30, color: C.muted, letterSpacing: "0.04em" }}>
            etsy.com/shop/CozyMamaCreationHS
          </div>
        </Rise>
      </AbsoluteFill>
    </AbsoluteFill>
  );
};

export const Pouch3DAd: React.FC = () => (
  <AbsoluteFill style={{ background: C.soft }}>
    <Sequence durationInFrames={CLIP}><Scene3D /></Sequence>
    <Sequence from={CLIP}><EndCard /></Sequence>
    <Grain />
    <AbsoluteFill style={{ pointerEvents: "none", background: "radial-gradient(ellipse at center, transparent 62%, rgba(60,40,40,0.14) 100%)" }} />
    <Audio src={staticFile("sfx/music.wav")} volume={(f) => 0.5 * interpolate(f, [AD3D_TOTAL - 20, AD3D_TOTAL], [1, 0], clamp)} />
    <Sequence from={CLIP - 2}><Audio src={staticFile("sfx/whoosh.wav")} volume={0.4} /></Sequence>
    <Sequence from={CLIP + 20}><Audio src={staticFile("sfx/chime.wav")} volume={0.35} /></Sequence>
  </AbsoluteFill>
);
