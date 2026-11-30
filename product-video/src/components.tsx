import React from "react";
import { AbsoluteFill, Img, interpolate, spring, staticFile, useCurrentFrame, useVideoConfig } from "remotion";
import { clamp, theme } from "./theme";

export const BgMesh: React.FC = () => {
  const frame = useCurrentFrame();
  const d1 = Math.sin(frame / 55) * 50, d2 = Math.cos(frame / 70) * 40;
  return (
    <AbsoluteFill style={{ background: theme.colors.bg }}>
      <div style={{ position: "absolute", width: 1300, height: 1300, borderRadius: "50%", top: -500, left: -400 + d1,
        filter: "blur(60px)", background: `radial-gradient(circle, ${theme.colors.primary}30, transparent 62%)` }} />
      <div style={{ position: "absolute", width: 1100, height: 1100, borderRadius: "50%", bottom: -420, right: -380 - d2,
        filter: "blur(70px)", background: `radial-gradient(circle, ${theme.colors.accent}30, transparent 65%)` }} />
    </AbsoluteFill>
  );
};

export const Grade: React.FC = () => (
  <AbsoluteFill style={{ pointerEvents: "none" }}>
    <AbsoluteFill style={{ backgroundColor: theme.colors.accent, mixBlendMode: "soft-light", opacity: 0.12 }} />
  </AbsoluteFill>
);

export const Grain: React.FC = () => {
  const frame = useCurrentFrame();
  const noise = `url("data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' width='220' height='220'%3E%3Cfilter id='n'%3E%3CfeTurbulence type='fractalNoise' baseFrequency='0.9' numOctaves='2'/%3E%3C/filter%3E%3Crect width='220' height='220' filter='url(%23n)' opacity='0.5'/%3E%3C/svg%3E")`;
  return <AbsoluteFill style={{ pointerEvents: "none", backgroundImage: noise, backgroundSize: "220px",
    backgroundPosition: `${(frame * 7) % 220}px ${(frame * 13) % 220}px`, opacity: 0.06, mixBlendMode: "multiply" }} />;
};

export const Vignette: React.FC = () => (
  <AbsoluteFill style={{ pointerEvents: "none",
    background: "radial-gradient(ellipse at center, transparent 58%, rgba(20,24,40,0.22) 100%)" }} />
);

export const KenBurns: React.FC<{ src: string; from?: number; to?: number; panX?: number; panY?: number;
  origin?: string }> = ({ src, from = 1, to = 1.1, panX = -25, panY = 0, origin = "50% 50%" }) => {
  const frame = useCurrentFrame();
  const { durationInFrames } = useVideoConfig();
  const p = interpolate(frame, [0, durationInFrames], [0, 1], { ...clamp, easing: theme.ease.inOut });
  const scale = interpolate(p, [0, 1], [from, to]);
  return (
    <AbsoluteFill style={{ overflow: "hidden" }}>
      <Img src={staticFile(src)} style={{ width: "100%", height: "100%", objectFit: "cover",
        transformOrigin: origin, filter: "saturate(1.08) contrast(1.04)",
        transform: `scale(${scale}) translate(${panX * p}px, ${panY * p}px)` }} />
    </AbsoluteFill>
  );
};

export const Rise: React.FC<{ delay?: number; children: React.ReactNode; dist?: number;
  style?: React.CSSProperties }> = ({ delay = 0, children, dist = 40, style }) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const p = spring({ frame: frame - delay, fps, config: theme.spring.smooth });
  return (
    <div style={{ opacity: p, transform: `translateY(${interpolate(p, [0, 1], [dist, 0])}px) scale(${interpolate(p, [0, 1], [0.94, 1])})`, ...style }}>
      {children}
    </div>
  );
};

export const WordReveal: React.FC<{ text: string; delay?: number; per?: number; style?: React.CSSProperties;
  highlight?: string }> = ({ text, delay = 0, per = 4, style, highlight }) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  return (
    <div style={{ display: "flex", flexWrap: "wrap", columnGap: 22, ...style }}>
      {text.split(" ").map((word, i) => {
        const p = spring({ frame: frame - delay - i * per, fps, config: theme.spring.snappy });
        const isHi = word === highlight;
        return (
          <span key={i} style={{ display: "inline-block", opacity: p,
            color: isHi ? theme.colors.primary : undefined,
            transform: `translateY(${interpolate(p, [0, 1], [34, 0])}px) scale(${interpolate(p, [0, 1], [0.9, 1])})` }}>
            {word}
          </span>
        );
      })}
    </div>
  );
};

// Scene wrapper: fast exit (last ~10 frames) applied to overlay graphics.
export const ExitWrap: React.FC<{ children: React.ReactNode }> = ({ children }) => {
  const frame = useCurrentFrame();
  const { durationInFrames } = useVideoConfig();
  const t = interpolate(frame, [durationInFrames - 26, durationInFrames - 14], [0, 1], { ...clamp, easing: theme.ease.in });
  return <AbsoluteFill style={{ opacity: 1 - t, transform: `translateY(${-36 * t}px)` }}>{children}</AbsoluteFill>;
};

// Small CSS/SVG heart glyph (no emoji), in theme color.
export const Heart: React.FC<{ size?: number; color?: string }> = ({ size = 28, color = theme.colors.primary }) => (
  <svg width={size} height={size} viewBox="0 0 24 24"><path fill={color}
    d="M12 21s-7.5-4.6-9.6-9.2C.9 8.4 3 4.5 6.6 4.5c2.1 0 3.6 1.2 4.4 2.6.8-1.4 2.3-2.6 4.4-2.6 3.6 0 5.7 3.9 4.2 7.3C19.5 16.4 12 21 12 21z" /></svg>
);

// Frosted caption card used in the product beats.
export const CaptionCard: React.FC<{ eyebrow: string; title: string; sub: string; highlight?: string;
  delay?: number; top?: boolean }> = ({ eyebrow, title, sub, highlight, delay = 8, top = false }) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const p = spring({ frame: frame - delay, fps, config: theme.spring.smooth });
  const line = spring({ frame: frame - delay - 14, fps, config: theme.spring.smooth });
  const float = Math.sin(frame / 30) * 3;
  return (
    <div style={{ position: "absolute", left: 70, right: 70, ...(top ? { top: 250 } : { bottom: 360 }), padding: "44px 52px 48px",
      borderRadius: 40, background: theme.colors.card, backdropFilter: "blur(18px)",
      boxShadow: "0 40px 80px -30px rgba(29,39,64,0.45)", border: "1px solid rgba(255,255,255,0.7)",
      opacity: p, transform: `translateY(${interpolate(p, [0, 1], [80, 0]) + float}px) scale(${interpolate(p, [0, 1], [0.95, 1])})` }}>
      <Rise delay={delay + 6} dist={20}>
        <div style={{ fontFamily: theme.fonts.script, fontStyle: "italic", fontSize: 44, fontWeight: 600,
          color: theme.colors.accent, letterSpacing: "0.02em" }}>{eyebrow}</div>
      </Rise>
      <WordReveal text={title} delay={delay + 10} highlight={highlight} style={{ fontFamily: theme.fonts.display,
        fontWeight: 700, fontSize: 82, lineHeight: 1.18, color: theme.colors.ink, marginTop: 8, letterSpacing: "-0.01em" }} />
      <div style={{ height: 4, width: 120 * line, background: theme.colors.accent, borderRadius: 4, margin: "22px 0 20px" }} />
      <Rise delay={delay + 24} dist={18}>
        <div style={{ fontFamily: theme.fonts.body, fontSize: 40, fontWeight: 500, color: theme.colors.inkDim, lineHeight: 1.4 }}>{sub}</div>
      </Rise>
    </div>
  );
};
