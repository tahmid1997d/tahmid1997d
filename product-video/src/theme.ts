// theme.ts — single source of truth. Never inline colors/easings in components.
import { Easing } from "remotion";
import "./fonts";

export const theme = {
  colors: {
    bg: "#F6F2EA", // cream, like the curtain
    bgAlt: "#ECE5D8",
    primary: "#4F72C9", // periwinkle — THE hero color (fabric blue)
    accent: "#B8945A", // embroidered gold
    ink: "#1D2740",
    inkDim: "#5B6478",
    card: "rgba(251, 249, 244, 0.86)",
    white: "#FFFFFF",
    glow: "rgba(79, 114, 201, 0.45)",
  },
  // Warm editorial look (v2): beige backdrop, brown line-work, gold trays.
  editorial: {
    bgTop: "#F6E7CF",
    bgBottom: "#EBCB9C",
    ink: "#5A3E2B",
    inkDim: "#8A6A50",
    gold: "#D9A05B",
    goldDeep: "#B97E3C",
    shadow: "rgba(90, 62, 43, 0.28)",
    cream: "#FBF4E8",
  },
  // CozyMama Creations brand (from cozymamacreations.netlify.app — see BRAND.md)
  cozy: {
    rose: "#A65869",
    leaf: "#437443",
    blush: "#E9B3A8",
    ink: "#1D1D1F",
    muted: "#6E6E73",
    soft: "#F5F4F1",
    cream: "#FBF8F4",
    white: "#FFFFFF",
    serif: "Instrument Serif",
    sans: "Jost",
  },
  fonts: {
    display: "Anek Bangla",
    body: "Hind Siliguri",
    script: "Cormorant Garamond",
  },
  ease: {
    out: Easing.bezier(0.16, 1, 0.3, 1),
    inOut: Easing.bezier(0.83, 0, 0.17, 1),
    in: Easing.bezier(0.7, 0, 0.84, 0),
  },
  spring: {
    snappy: { damping: 14, stiffness: 160, mass: 0.6 },
    smooth: { damping: 20, stiffness: 90, mass: 1 },
    bouncy: { damping: 11, stiffness: 170, mass: 0.7 },
  },
} as const;

export const clamp = { extrapolateLeft: "clamp", extrapolateRight: "clamp" } as const;
