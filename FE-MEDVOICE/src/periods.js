// Blok periode Subjektif (S). Tiap kalimat S tetap satu baris (bukti, tanda "Perlu dicek", dan id versi tetap per kalimat);
// kalimat dengan period_order yang sama membentuk satu blok berjudul period_label. Logika di sini murni agar bisa diuji.
// Batas sama dengan server (domain consult MaxPeriodOrder dan CHECK migrasi 000011).
export const MAX_PERIOD_ORDER = 50;
export const MAX_PERIOD_LABEL = 80;

const orderOf = (r) => (Number.isInteger(r.period_order) ? r.period_order : 0);
const labelOf = (r) => (r.period_label || "").trim();

// normalizePeriods: urutkan baris S per blok (stabil) dan beri nomor urut 0..n tanpa celah, maksimal MAX_PERIOD_ORDER.
// Dua blok dengan nomor sama tetapi judul berbeda dipisah, sesuai urutan kemunculannya.
export function normalizePeriods(rows) {
  const keys = [];
  const groups = new Map();
  rows.forEach((r, i) => {
    const key = `${orderOf(r)}\u0000${labelOf(r)}`;
    if (!groups.has(key)) { groups.set(key, []); keys.push({ key, order: orderOf(r), first: i }); }
    groups.get(key).push(r);
  });
  keys.sort((a, b) => a.order - b.order || a.first - b.first);
  const out = [];
  keys.forEach(({ key }, n) => {
    for (const r of groups.get(key)) { r.period_order = Math.min(n, MAX_PERIOD_ORDER); r.period_label = labelOf(r); out.push(r); }
  });
  return out;
}

// periodBlocks: baris S yang sudah dinormalkan -> [{ order, label, rows }].
export function periodBlocks(rows) {
  const blocks = [];
  for (const r of rows) {
    const last = blocks[blocks.length - 1];
    if (last && last.order === orderOf(r)) last.rows.push(r);
    else blocks.push({ order: orderOf(r), label: labelOf(r), rows: [r] });
  }
  return blocks;
}

// moveBlock: pindahkan blok bernomor `order` naik (-1) atau turun (+1); kembalikan baris yang sudah dinormalkan ulang.
export function moveBlock(rows, order, delta) {
  const blocks = periodBlocks(rows);
  const i = blocks.findIndex((b) => b.order === order);
  const j = i + delta;
  if (i < 0 || j < 0 || j >= blocks.length) return rows;
  [blocks[i], blocks[j]] = [blocks[j], blocks[i]];
  blocks.forEach((b, n) => b.rows.forEach((r) => (r.period_order = n)));
  return normalizePeriods(blocks.flatMap((b) => b.rows));
}

// setLabel: ganti judul satu blok (semua kalimatnya), dipotong ke batas server.
export function setLabel(rows, order, label) {
  const clean = String(label).slice(0, MAX_PERIOD_LABEL);
  for (const r of rows) if (orderOf(r) === order) r.period_label = clean;
}

// markerParts: pecah kalimat agar penanda (+) dan (-) bisa diberi gaya. Penanda tetap berupa teks, jadi maknanya
// tidak bergantung pada warna.
export function markerParts(text) {
  const out = [];
  for (const piece of String(text).split(/(\(\+\)|\(-\)|\(−\))/)) {
    if (!piece) continue;
    out.push({ text: piece, mark: piece === "(+)" ? "plus" : piece === "(-)" || piece === "(−)" ? "minus" : null });
  }
  return out;
}

// subjectiveText: teks S untuk disalin; sama bentuknya dengan yang dikirim ke SIMRS (judul periode satu baris,
// paragraf di bawahnya). Kalimat tanpa judul tetap satu kalimat per baris.
export function subjectiveText(rows) {
  const out = [];
  for (const b of periodBlocks(rows)) {
    const texts = b.rows.map((r) => r.text.trim()).filter(Boolean);
    if (!texts.length) continue;
    if (b.label) out.push(`${b.label}\n${texts.join(" ")}`);
    else out.push(...texts.map((t) => "- " + t));
  }
  return out.join("\n");
}
