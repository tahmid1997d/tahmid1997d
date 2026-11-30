import React from "react";
import { AbsoluteFill, Img, interpolate, spring, staticFile, useCurrentFrame, useVideoConfig } from "remotion";
import { clamp, theme } from "../theme";

const E = theme.editorial;

export const WarmBg: React.FC = () => {
  const frame = useCurrentFrame();
  const d = Math.sin(frame / 60) * 40;
  return (
    <AbsoluteFill style={{ background: `linear-gradient(180deg, ${E.bgTop} 0%, ${E.bgBottom} 100%)` }}>
      <div style={{ position: "absolute", width: 1400, height: 1400, borderRadius: "50%", left: -160 + d, top: 380,
        filter: "blur(80px)", background: `radial-gradient(circle, ${E.cream}CC, transparent 60%)` }} />
    </AbsoluteFill>
  );
};

export const Grain: React.FC<{ opacity?: number }> = ({ opacity = 0.07 }) => {
  const frame = useCurrentFrame();
  const noise = `url("data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' width='220' height='220'%3E%3Cfilter id='n'%3E%3CfeTurbulence type='fractalNoise' baseFrequency='0.9' numOctaves='2'/%3E%3C/filter%3E%3Crect width='220' height='220' filter='url(%23n)' opacity='0.5'/%3E%3C/svg%3E")`;
  return <AbsoluteFill style={{ pointerEvents: "none", backgroundImage: noise, backgroundSize: "220px",
    backgroundPosition: `${(frame * 7) % 220}px ${(frame * 13) % 220}px`, opacity, mixBlendMode: "multiply" }} />;
};

export const Vignette: React.FC = () => (
  <AbsoluteFill style={{ pointerEvents: "none",
    background: "radial-gradient(ellipse at center, transparent 60%, rgba(90,62,43,0.18) 100%)" }} />
);

// Spaced uppercase line that tracks in (letter-spacing tightens) while rising.
export const TrackIn: React.FC<{ text: string; delay?: number; size?: number; color?: string; weight?: number;
  spacing?: number }> = ({ text, delay = 0, size = 40, color = E.ink, weight = 500, spacing = 0.32 }) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const p = spring({ frame: frame - delay, fps, config: theme.spring.smooth });
  return (
    <div style={{ fontFamily: theme.fonts.display, fontWeight: weight, fontSize: size, color, textAlign: "center",
      letterSpacing: `${interpolate(p, [0, 1], [spacing + 0.25, spacing])}em`, opacity: p,
      transform: `translateY(${interpolate(p, [0, 1], [24, 0])}px)`, paddingLeft: `${spacing}em` }}>{text}</div>
  );
};

// One gondola: hook on the cable, rod, cap, arched cage, gold tray, product inside.
export const Gondola: React.FC<{ src: string; w?: number; productW: number; angle: number; big?: boolean }> = ({ src, w = 290, productW, angle, big }) => {
  const rod = big ? 60 : 130, cageH = big ? 380 : 270;
  return (
    <div style={{ position: "absolute", left: -w / 2, top: 0, width: w, height: rod + cageH + 60,
      transformOrigin: "50% 0%", transform: `rotate(${angle}deg)` }}>
      <svg width={w} height={rod + cageH + 40} style={{ position: "absolute", left: 0, top: 0, overflow: "visible" }}>
        <g fill="none" stroke={E.ink} strokeWidth={4} strokeLinecap="round">
          {/* hook */}
          <path d={`M ${w / 2} 58 L ${w / 2} 30 C ${w / 2} 8, ${w / 2 + 22} 8, ${w / 2 + 22} 28 C ${w / 2 + 22} 40, ${w / 2 + 6} 44, ${w / 2} 44`} />
          <circle cx={w / 2} cy={58} r={6} />
          <line x1={w / 2} y1={64} x2={w / 2} y2={rod} />
          {/* cap */}
          <path d={`M ${w / 2 - 34} ${rod + 22} L ${w / 2 - 26} ${rod} L ${w / 2 + 26} ${rod} L ${w / 2 + 34} ${rod + 22} Z`} />
          {/* arched cage */}
          <path d={`M 14 ${rod + cageH} L 14 ${rod + 110} C 14 ${rod + 40}, 60 ${rod + 22}, ${w / 2} ${rod + 22} C ${w - 60} ${rod + 22}, ${w - 14} ${rod + 40}, ${w - 14} ${rod + 110} L ${w - 14} ${rod + cageH}`} />
        </g>
        {/* gold tray */}
        <rect x={4} y={rod + cageH - 6} width={w - 8} height={34} rx={17} fill={E.gold} />
        <rect x={4} y={rod + cageH + 12} width={w - 8} height={16} rx={8} fill={E.goldDeep} opacity={0.5} />
      </svg>
      <Img src={staticFile(src)} style={{ position: "absolute", width: productW, left: (w - productW) / 2,
        bottom: 66, filter: `drop-shadow(0 10px 14px ${E.shadow})` }} />
    </div>
  );
};

export const fadeExit = (frame: number, dur: number, len = 14) =>
  interpolate(frame, [dur - len, dur], [1, 0], { ...clamp, easing: theme.ease.in });
