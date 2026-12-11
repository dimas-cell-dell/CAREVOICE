import test from "node:test";
import assert from "node:assert/strict";
import { FRAME } from "./detector.js";
import { WINDOW, createQualityMeter, frameStats } from "./quality.js";

const tone = (amp) => Float32Array.from({ length: FRAME }, (_, i) => amp * Math.sin(i / 5));
const feed = (meter, amp, n) => { let s; for (let i = 0; i < n; i++) s = meter.push(tone(amp)); return s; };

test("frameStats menghitung RMS dan puncak", () => {
  const { rms, peak } = frameStats(Float32Array.from([0.5, -1, 0, 0.5]));
  assert.equal(peak, 1);
  assert.ok(Math.abs(rms - Math.sqrt(1.5 / 4)) < 1e-9);
});

test("ucapan normal tetap ok", () => {
  assert.equal(feed(createQualityMeter(), 0.2, WINDOW * 2), "ok");
});

test("sampel menyentuh batas ditandai clipping", () => {
  const m = createQualityMeter();
  assert.equal(feed(m, 1.2, WINDOW), "clipping");
  // Kembali normal setelah satu jendela tanpa clipping dengan ucapan cukup.
  assert.equal(feed(m, 0.2, WINDOW), "ok");
});

test("ucapan pelan ditandai pelan, hening tidak mengubah keadaan", () => {
  const m = createQualityMeter();
  assert.equal(feed(m, 0.012, WINDOW), "pelan");   // RMS ~0,0085: di atas ambang suara, di bawah ambang pelan
  assert.equal(feed(m, 0, WINDOW), "pelan");
  assert.equal(feed(m, 0.2, WINDOW), "ok");
});

test("keadaan hanya berubah di akhir jendela", () => {
  const m = createQualityMeter();
  assert.equal(feed(m, 1.2, WINDOW - 1), "ok");
  assert.equal(m.push(tone(1.2)), "clipping");
});
