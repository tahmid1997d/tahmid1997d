import React from "react";
import { AbsoluteFill, interpolate, spring, useCurrentFrame, useVideoConfig } from "remotion";
import { ExitWrap, Heart, KenBurns, Rise, WordReveal } from "../components";
import { clamp, theme } from "../theme";

export const Hook: React.FC = () => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  // photo punches in from 1.18 → settles, then slow Ken Burns continues
  const punch = spring({ frame, fps, config: theme.spring.smooth });
  const pill = spring({ frame: frame - 34, fps, config: theme.spring.bouncy });
  const veil = interpolate(frame, [0, 18], [0, 1], { ...clamp, easing: theme.ease.out });
  return (
    <AbsoluteFill>
      <AbsoluteFill style={{ transform: `scale(${interpolate(punch, [0, 1], [1.18, 1])})`, opacity: interpolate(punch, [0, 0.4], [0, 1], clamp) }}>
        <KenBurns src="pair.jpg" from={1.02} to={1.12} panX={-20} panY={-30} origin="55% 70%" />
      </AbsoluteFill>
      {/* cream veil behind headline for legibility */}
      <AbsoluteFill style={{ opacity: veil, background: `linear-gradient(180deg, ${theme.colors.bg}F2 0%, ${theme.colors.bg}CC 30%, transparent 48%)` }} />
      <ExitWrap>
        <div style={{ position: "absolute", top: 230, left: 80, right: 80 }}>
          <Rise delay={4} dist={20}>
            <div style={{ display: "flex", alignItems: "center", gap: 14, fontFamily: theme.fonts.script, fontStyle: "italic",
              fontSize: 50, fontWeight: 600, color: theme.colors.accent }}>
              <Heart size={30} color={theme.colors.accent} /> Handmade with love
            </div>
          </Rise>
          <WordReveal text="হাতে তৈরি কুইল্টেড" delay={10} per={5} style={{ fontFamily: theme.fonts.display, fontWeight: 800,
            fontSize: 118, lineHeight: 1.12, color: theme.colors.ink, marginTop: 10, letterSpacing: "-0.015em" }} />
          <div style={{ marginTop: 6, display: "inline-block", position: "relative" }}>
            <div style={{ position: "absolute", inset: "4px -24px 0 -24px", borderRadius: 999, background: theme.colors.primary,
              transform: `scaleX(${pill})`, transformOrigin: "left center", boxShadow: `0 0 60px ${theme.colors.glow}` }} />
            <WordReveal text="কসমেটিক পাউচ" delay={22} per={5} style={{ position: "relative", fontFamily: theme.fonts.display,
              fontWeight: 800, fontSize: 118, lineHeight: 1.25, color: interpolate(pill, [0, 1], [0, 1]) > 0.5 ? theme.colors.white : theme.colors.ink }} />
          </div>
        </div>
      </ExitWrap>
    </AbsoluteFill>
  );
};
