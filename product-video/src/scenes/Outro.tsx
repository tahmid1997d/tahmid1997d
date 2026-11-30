import React from "react";
import { AbsoluteFill, Img, interpolate, spring, staticFile, useCurrentFrame, useVideoConfig } from "remotion";
import { BgMesh, Heart, Rise, WordReveal } from "../components";
import { clamp, theme } from "../theme";

const cards = [
  { src: "zipper.jpg", x: -250, y: 30, r: -9 },
  { src: "scrunchie.jpg", x: 250, y: 30, r: 9 },
  { src: "size.jpg", x: 0, y: -10, r: 0 },
];

export const Outro: React.FC = () => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const cta = spring({ frame: frame - 48, fps, config: theme.spring.bouncy });
  const pulse = 1 + Math.sin(Math.max(0, frame - 70) / 9) * 0.02;
  return (
    <AbsoluteFill>
      <BgMesh />
      <div style={{ position: "absolute", top: 300, left: 0, right: 0, height: 760 }}>
        {cards.map((c, i) => {
          const p = spring({ frame: frame - 2 - i * 6, fps, config: theme.spring.smooth });
          const fl = Math.sin((frame + i * 20) / 28) * 6;
          const zoom = interpolate(frame, [0, 150], [1, 1.08], { ...clamp, easing: theme.ease.inOut });
          return (
            <div key={i} style={{ position: "absolute", left: "50%", top: 0, width: 420, height: 700, marginLeft: -210,
              borderRadius: 28, overflow: "hidden", border: "10px solid #fff", background: "#fff",
              boxShadow: "0 40px 80px -24px rgba(29,39,64,0.45)", opacity: p,
              transform: `translate(${c.x * p}px, ${c.y + interpolate(p, [0, 1], [160, 0]) + fl}px) rotate(${c.r * p}deg) scale(${interpolate(p, [0, 1], [0.8, 1])})` }}>
              <Img src={staticFile(c.src)} style={{ width: "100%", height: "100%", objectFit: "cover", transform: `scale(${zoom * 1.15})`, transformOrigin: "50% 62%" }} />
            </div>
          );
        })}
      </div>
      <div style={{ position: "absolute", top: 1110, left: 70, right: 70, textAlign: "center", display: "flex", flexDirection: "column", alignItems: "center" }}>
        <WordReveal text="আপনার প্রিয় জিনিসের জন্য" delay={22} per={4} style={{ justifyContent: "center", fontFamily: theme.fonts.display,
          fontWeight: 700, fontSize: 74, color: theme.colors.ink, lineHeight: 1.2 }} />
        <WordReveal text="সুন্দর একটা ঘর" delay={34} per={4} style={{ justifyContent: "center", fontFamily: theme.fonts.display,
          fontWeight: 700, fontSize: 74, color: theme.colors.ink, lineHeight: 1.2 }} />
        <div style={{ marginTop: 46, padding: "26px 64px 22px", borderRadius: 999, background: theme.colors.primary, color: theme.colors.white,
          fontFamily: theme.fonts.display, fontWeight: 700, fontSize: 60, display: "flex", alignItems: "center", gap: 20,
          boxShadow: `0 0 60px ${theme.colors.glow}, 0 0 120px ${theme.colors.primary}33`,
          opacity: cta, transform: `scale(${interpolate(cta, [0, 1], [0.6, 1]) * pulse}) translateY(${interpolate(cta, [0, 1], [30, 0])}px)` }}>
          <Heart size={44} color={theme.colors.white} /> এখনই অর্ডার করুন
        </div>
        <Rise delay={62} dist={16}>
          <div style={{ marginTop: 30, fontFamily: theme.fonts.body, fontSize: 40, fontWeight: 500, color: theme.colors.inkDim }}>
            ইনবক্সে মেসেজ দিন · হোম ডেলিভারি
          </div>
        </Rise>
      </div>
    </AbsoluteFill>
  );
};
