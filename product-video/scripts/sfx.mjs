// Synthesizes a tiny deterministic SFX + music kit as 16-bit WAVs.
import fs from "node:fs";
const SR = 44100;
function wav(path, samples) {
  const buf = Buffer.alloc(44 + samples.length * 2);
  buf.write("RIFF", 0); buf.writeUInt32LE(36 + samples.length * 2, 4); buf.write("WAVE", 8);
  buf.write("fmt ", 12); buf.writeUInt32LE(16, 16); buf.writeUInt16LE(1, 20); buf.writeUInt16LE(1, 22);
  buf.writeUInt32LE(SR, 24); buf.writeUInt32LE(SR * 2, 28); buf.writeUInt16LE(2, 32); buf.writeUInt16LE(16, 34);
  buf.write("data", 36); buf.writeUInt32LE(samples.length * 2, 40);
  samples.forEach((s, i) => buf.writeInt16LE(Math.max(-1, Math.min(1, s)) * 32767, 44 + i * 2));
  fs.writeFileSync(path, buf);
}
let seed = 7; const rnd = () => ((seed = (seed * 16807) % 2147483647) / 2147483647) * 2 - 1;
// soft whoosh: filtered noise with bell envelope
{ const n = SR * 0.6, out = []; let lp = 0;
  for (let i = 0; i < n; i++) { const t = i / n; const env = Math.sin(Math.PI * t) ** 2;
    const a = 0.02 + 0.25 * Math.sin(Math.PI * t); lp += a * (rnd() - lp); out.push(lp * env * 0.9); }
  wav("public/sfx/whoosh.wav", out); }
// chime: bell partials
{ const n = SR * 1.6, out = []; const f = [1318.5, 1975.5, 2637];
  for (let i = 0; i < n; i++) { const t = i / SR; let s = 0;
    f.forEach((fr, k) => s += Math.sin(2 * Math.PI * fr * t) * Math.exp(-t * (3 + k * 2)) / (k + 1));
    out.push(s * 0.25 * Math.min(1, t * 200)); }
  wav("public/sfx/chime.wav", out); }
// music bed: gentle detuned pad chord progression + soft pluck arp, 20s
{ const dur = 20.5, n = Math.floor(SR * dur), out = new Float32Array(n);
  const chords = [[261.63, 329.63, 392, 493.88],[220, 261.63, 329.63, 392],[174.61, 220, 261.63, 329.63],[196, 246.94, 293.66, 392]];
  const bar = 2.5; // 96 BPM-ish, 4 beats = 2.5s
  for (let i = 0; i < n; i++) { const t = i / SR; const c = chords[Math.floor(t / bar) % 4]; const tb = t % bar;
    const xf = Math.min(1, tb / 0.4) ; let s = 0;
    c.forEach(fr => { s += Math.sin(2*Math.PI*fr*t) + Math.sin(2*Math.PI*fr*1.004*t); });
    s *= 0.035 * (0.6 + 0.4 * xf);
    const beat = 0.625, tb2 = t % beat, idx = Math.floor(t / beat) % 4;
    const nf = c[idx] * 2; s += Math.sin(2*Math.PI*nf*tb2) * Math.exp(-tb2 * 6) * 0.09;
    const fade = Math.min(1, t / 1.2, (dur - t) / 1.5); out[i] = s * fade; }
  wav("public/sfx/music.wav", Array.from(out)); }
console.log("sfx ok");
