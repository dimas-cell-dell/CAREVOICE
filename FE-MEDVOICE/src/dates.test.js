import test from "node:test";
import assert from "node:assert/strict";
import { addDays, daysInclusive, isYmd, presetOf, PRESETS, rangeError, rangeLabel, ymd } from "./dates.js";

test("ymd memakai komponen tanggal lokal, bukan UTC", () => {
  // 00:30 waktu lokal tanggal 11: toISOString() di zona UTC+7 akan memberi tanggal 10.
  assert.equal(ymd(new Date(2026, 11, 11, 0, 30)), "2026-12-11");
  assert.equal(ymd(new Date(2026, 0, 5, 23, 59)), "2026-01-05");
});

test("addDays melintasi bulan, tahun, dan tahun kabisat", () => {
  assert.equal(addDays("2026-12-31", 1), "2027-01-01");
  assert.equal(addDays("2026-03-01", -1), "2026-02-28");
  assert.equal(addDays("2028-03-01", -1), "2028-02-29");
  assert.equal(addDays("2026-12-11", -29), "2026-11-12");
});

test("isYmd menolak tanggal yang tidak ada dan format lain", () => {
  assert.ok(isYmd("2026-02-28"));
  assert.ok(!isYmd("2026-02-30"));
  assert.ok(!isYmd("11-12-2026"));
  assert.ok(!isYmd(""));
});

test("pintasan dihitung dari hari ini RS", () => {
  const t = "2026-12-11";
  const r = Object.fromEntries(PRESETS.map((p) => [p.key, p.range(t)]));
  assert.deepEqual(r.today, ["2026-12-11", "2026-12-11"]);
  assert.deepEqual(r["7d"], ["2026-12-05", "2026-12-11"]);
  assert.deepEqual(r["30d"], ["2026-11-12", "2026-12-11"]);
  assert.deepEqual(r.month, ["2026-12-01", "2026-12-11"]);
  assert.equal(daysInclusive(...r["7d"]), 7);
  assert.equal(daysInclusive(...r["30d"]), 30);
  assert.equal(presetOf("2026-12-05", "2026-12-11", t), "7d");
  assert.equal(presetOf("2026-12-04", "2026-12-11", t), "", "rentang buatan sendiri bukan pintasan");
});

test("validasi rentang", () => {
  assert.equal(rangeError("2026-12-01", "2026-12-11"), "");
  assert.equal(rangeError("2026-12-11", ""), "", "boleh hanya salah satu");
  assert.match(rangeError("2026-12-12", "2026-12-11"), /tidak boleh setelah/);
  assert.equal(rangeError("2025-12-11", "2026-12-11"), "", "366 hari inklusif masih boleh");
  assert.match(rangeError("2025-12-10", "2026-12-11"), /maksimal 366/);
  assert.match(rangeError("2026-02-30", ""), /tidak valid/);
});

test("label rentang", () => {
  assert.equal(rangeLabel("2026-12-12", "2026-12-18"), "12–18 Des 2026");
  assert.equal(rangeLabel("2026-12-11", "2026-12-11"), "11 Des 2026");
  assert.equal(rangeLabel("2026-11-28", "2026-12-03"), "28 Nov – 3 Des 2026");
  assert.equal(rangeLabel("2025-12-28", "2026-01-03"), "28 Des 2025 – 3 Jan 2026");
  assert.equal(rangeLabel("2026-12-01", ""), "sejak 1 Des 2026");
  assert.equal(rangeLabel("", "2026-12-01"), "sampai 1 Des 2026");
  assert.equal(rangeLabel("", ""), "");
});
