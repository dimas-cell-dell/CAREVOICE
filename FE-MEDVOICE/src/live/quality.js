// Indikator kualitas input mikrofon. Murni (tanpa DOM) agar bisa diuji.
// Dinilai per jendela 3 dtk (150 frame x 20 ms): "clipping" bila sampel menyentuh batas
// pada lebih dari 2% frame, "pelan" bila ada cukup ucapan tetapi rata-rata RMS-nya rendah.
// Hanya peringatan untuk pengguna; audio yang direkam dan dikirim tidak diubah.
export const WINDOW = 150;

const DEFAULTS = {
  window: WINDOW,
  clipLevel: 0.98,   // |sampel| >= 0.98 dianggap menyentuh batas (PCM float -1..1)
  clipRatio: 0.02,
  speechRms: 0.006,  // sama dengan minRms detektor: frame berisi suara
  quietRms: 0.015,   // ~-36 dBFS: ucapan rata-rata di bawah ini sulit ditranskripsi
  minSpeech: 25,     // butuh >= 500 ms suara dalam jendela sebelum menilai "pelan"
};

export function frameStats(fr) {
  let s = 0, peak = 0;
  for (let i = 0; i < fr.length; i++) {
    const v = fr[i];
    s += v * v;
    const a = v < 0 ? -v : v;
    if (a > peak) peak = a;
  }
  return { rms: Math.sqrt(s / fr.length), peak };
}

/** push(frame) mengembalikan keadaan terbaru: "ok" | "clipping" | "pelan". */
export function createQualityMeter(opts = {}) {
  const o = { ...DEFAULTS, ...opts };
  let frames = 0, clipped = 0, speech = 0, speechSum = 0, state = "ok";
  return {
    push(fr) {
      const { rms, peak } = frameStats(fr);
      frames++;
      if (peak >= o.clipLevel) clipped++;
      if (rms > o.speechRms) { speech++; speechSum += rms; }
      if (frames >= o.window) {
        if (clipped / frames > o.clipRatio) state = "clipping";
        else if (speech >= o.minSpeech) state = speechSum / speech < o.quietRms ? "pelan" : "ok";
        // Jendela tanpa cukup ucapan tidak memberi bukti baru: keadaan lama dipertahankan.
        frames = clipped = speech = speechSum = 0;
      }
      return state;
    },
    get state() { return state; },
  };
}
