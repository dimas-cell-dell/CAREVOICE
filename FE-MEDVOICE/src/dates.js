// Tanggal kalender berbentuk "YYYY-MM-DD" untuk filter. Semua hitungan memakai komponen tanggal, bukan toISOString()
// (itu UTC dan bisa meleset sehari di Asia/Jakarta). "Hari ini" sebaiknya datang dari server (zona waktu RS);
// ymd(new Date()) hanya cadangan sebelum jawaban server pertama tiba.

const pad = (n) => String(n).padStart(2, "0");
const RE = /^(\d{4})-(\d{2})-(\d{2})$/;

// ymd: tanggal lokal (komponen kalender) dari objek Date.
export const ymd = (d = new Date()) => `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())}`;

// isYmd: string tanggal kalender yang benar-benar ada (menolak 2026-02-30).
export function isYmd(s) {
  const m = RE.exec(s || "");
  if (!m) return false;
  const d = new Date(Date.UTC(+m[1], +m[2] - 1, +m[3]));
  return d.getUTCFullYear() === +m[1] && d.getUTCMonth() === +m[2] - 1 && d.getUTCDate() === +m[3];
}

// addDays: geser n hari pada kalender (UTC murni, jadi tidak terpengaruh zona atau jam musim panas).
export function addDays(s, n) {
  const [y, m, d] = s.split("-").map(Number);
  const t = new Date(Date.UTC(y, m - 1, d + n));
  return `${t.getUTCFullYear()}-${pad(t.getUTCMonth() + 1)}-${pad(t.getUTCDate())}`;
}

// daysInclusive: banyak hari dari a sampai b, inklusif (a = b -> 1).
export function daysInclusive(a, b) {
  const t = (s) => { const [y, m, d] = s.split("-").map(Number); return Date.UTC(y, m - 1, d); };
  return Math.round((t(b) - t(a)) / 86400000) + 1;
}

// Pintasan rentang relatif terhadap "hari ini" RS. Nilai: [dari, sampai].
export const PRESETS = [
  { key: "today", label: "Hari ini", range: (t) => [t, t] },
  { key: "7d", label: "7 hari terakhir", range: (t) => [addDays(t, -6), t] },
  { key: "30d", label: "30 hari terakhir", range: (t) => [addDays(t, -29), t] },
  { key: "month", label: "Bulan ini", range: (t) => [t.slice(0, 8) + "01", t] },
];

// presetOf: kunci pintasan yang persis sama dengan rentang ini, atau "" bila rentang buatan sendiri.
export function presetOf(from, to, today) {
  const hit = PRESETS.find((p) => { const [f, t] = p.range(today); return f === from && t === to; });
  return hit ? hit.key : "";
}

const MONTHS = ["Jan", "Feb", "Mar", "Apr", "Mei", "Jun", "Jul", "Agu", "Sep", "Okt", "Nov", "Des"];
const human = (s, withYear = true) => { const [y, m, d] = s.split("-").map(Number); return `${d} ${MONTHS[m - 1]}` + (withYear ? ` ${y}` : ""); };

// rangeLabel: ringkasan rentang aktif untuk ditampilkan, mis. "12–18 Des 2026", "sejak 1 Des 2026".
export function rangeLabel(from, to) {
  if (from && to) {
    if (from === to) return human(from);
    const [fy, fm] = from.split("-"), [ty, tm] = to.split("-");
    if (fy === ty && fm === tm) return `${Number(from.slice(8))}–${human(to)}`;
    return `${human(from, fy !== ty)} – ${human(to)}`;
  }
  if (from) return `sejak ${human(from)}`;
  if (to) return `sampai ${human(to)}`;
  return "";
}

// rangeError: pesan Indonesia bila rentang tidak sah (dicek juga oleh server), atau "" bila sah.
export const MAX_RANGE_DAYS = 366;
export function rangeError(from, to) {
  if ((from && !isYmd(from)) || (to && !isYmd(to))) return "Tanggal tidak valid.";
  if (from && to && from > to) return "Tanggal awal tidak boleh setelah tanggal akhir.";
  if (from && to && daysInclusive(from, to) > MAX_RANGE_DAYS) return `Rentang tanggal maksimal ${MAX_RANGE_DAYS} hari.`;
  return "";
}
