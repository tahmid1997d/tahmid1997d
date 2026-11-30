// Local font loading (fonts live in public/fonts so rendering works offline).
import { continueRender, delayRender, staticFile } from "remotion";

const BENGALI = "U+0951-0952, U+0964-0965, U+0980-09FE, U+1CD0-1CF9, U+200C-200D, U+20B9, U+25CC, U+A8F1";
const LATIN = "U+0000-00FF, U+0131, U+0152-0153, U+02BB-02BC, U+02C6, U+02DA, U+02DC, U+2000-206F, U+2074, U+20AC, U+2122, U+2191, U+2193, U+2212, U+2215, U+FEFF, U+FFFD";

const faces: [string, string, string, string, string][] = [
  ["Anek Bangla", "AnekBangla-normal-700-bengali.woff2", "normal", "100 800", BENGALI],
  ["Anek Bangla", "AnekBangla-normal-700-latin.woff2", "normal", "100 800", LATIN],
  ["Hind Siliguri", "HindSiliguri-normal-500-bengali.woff2", "normal", "500", BENGALI],
  ["Hind Siliguri", "HindSiliguri-normal-500-latin.woff2", "normal", "500", LATIN],
  ["Cormorant Garamond", "CormorantGaramond-italic-600-latin.woff2", "italic", "600", LATIN],
  // CozyMama Creations brand fonts (from the website)
  ["Instrument Serif", "InstrumentSerif-normal-400-latin.woff2", "normal", "400", LATIN],
  ["Instrument Serif", "InstrumentSerif-italic-400-latin.woff2", "italic", "400", LATIN],
  ["Jost", "Jost-normal-500-latin.woff2", "normal", "100 900", LATIN],
];

const handle = delayRender("Loading local fonts");
Promise.all(faces.map(async ([family, file, style, weight, unicodeRange]) => {
  const f = new FontFace(family, `url(${staticFile(`fonts/${file}`)}) format("woff2")`, { style, weight, unicodeRange });
  await f.load();
  document.fonts.add(f);
})).then(() => continueRender(handle)).catch((e) => { console.error(e); continueRender(handle); });
