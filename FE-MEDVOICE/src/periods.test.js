import test from "node:test";
import assert from "node:assert/strict";
import { markerParts, MAX_PERIOD_ORDER, moveBlock, normalizePeriods, periodBlocks, setLabel, subjectiveText } from "./periods.js";

const row = (text, period_label = "", period_order = 0) => ({ section: "S", text, period_label, period_order });

test("normalizePeriods mengurutkan blok stabil dan menomori ulang tanpa celah", () => {
  const rows = normalizePeriods([
    row("Batuk (+).", "Hari Masuk Rumah Sakit", 4),
    row("Demam (+) sejak 3 hari.", "3 Hari Sebelum Masuk Rumah Sakit", 1),
    row("Pilek (+).", "Hari Masuk Rumah Sakit", 4),
  ]);
  assert.deepEqual(rows.map((r) => [r.text, r.period_order]), [["Demam (+) sejak 3 hari.", 0], ["Batuk (+).", 1], ["Pilek (+).", 1]]);
});

test("normalizePeriods memisah blok bernomor sama dengan judul berbeda dan menjaga batas server", () => {
  const rows = normalizePeriods([row("A.", "", 0), row("B.", "Hari Masuk Rumah Sakit", 0)]);
  assert.deepEqual(periodBlocks(rows).map((b) => [b.order, b.label]), [[0, ""], [1, "Hari Masuk Rumah Sakit"]]);
  const many = normalizePeriods(Array.from({ length: 60 }, (_, i) => row(`K${i}.`, `P${i}`, i)));
  assert.equal(Math.max(...many.map((r) => r.period_order)), MAX_PERIOD_ORDER);
});

test("moveBlock menukar blok dan setLabel mengganti judul semua kalimat blok", () => {
  let rows = normalizePeriods([row("A.", "Satu", 0), row("B.", "Dua", 1), row("C.", "Dua", 1)]);
  rows = moveBlock(rows, 1, -1);
  assert.deepEqual(rows.map((r) => [r.text, r.period_label, r.period_order]), [["B.", "Dua", 0], ["C.", "Dua", 0], ["A.", "Satu", 1]]);
  assert.equal(moveBlock(rows, 0, -1), rows);
  setLabel(rows, 0, "x".repeat(100));
  assert.equal(rows[1].period_label.length, 80);
});

test("markerParts menandai (+) dan (-) sebagai teks, bukan warna saja", () => {
  assert.deepEqual(markerParts("Demam (+), mual (-)."), [
    { text: "Demam ", mark: null }, { text: "(+)", mark: "plus" }, { text: ", mual ", mark: null }, { text: "(-)", mark: "minus" }, { text: ".", mark: null },
  ]);
});

test("subjectiveText: judul periode satu baris, paragraf di bawahnya; tanpa judul per baris", () => {
  const rows = normalizePeriods([row("Demam (+).", "3 Hari Sebelum Masuk Rumah Sakit", 0), row("Batuk (-).", "3 Hari Sebelum Masuk Rumah Sakit", 0), row("Catatan dokter.", "", 1), row("  ", "", 1)]);
  assert.equal(subjectiveText(rows), "3 Hari Sebelum Masuk Rumah Sakit\nDemam (+). Batuk (-).\n- Catatan dokter.");
});
