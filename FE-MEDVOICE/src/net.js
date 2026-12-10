// Keadaan koneksi dan umpan balik global (toast). Dipakai api.js dan ditampilkan App.vue, jadi setiap halaman otomatis
// mendapat penanganan jaringan putus / server mati tanpa menulis ulang logikanya.
import { reactive } from "vue";

// online: browser punya jaringan. serverDown: permintaan terakhir tidak sampai ke server (jaringan gagal, timeout, atau
// gateway 502-504 dari proxy). pending: jumlah permintaan yang sedang berjalan (untuk garis memuat di atas halaman).
// rev: naik saat pengguna meminta data dimuat ulang setelah koneksi pulih.
export const net = reactive({ online: typeof navigator === "undefined" ? true : navigator.onLine, serverDown: false, pending: 0, rev: 0, probing: false });

// ---- toast
export const toasts = reactive([]);
let seq = 0;
// kind: "ok" | "err" | "info". action: { label, run } opsional. Pesan yang sama tidak ditumpuk.
export function toast(text, kind = "info", { ms, action } = {}) {
  const same = toasts.find((t) => t.text === text && t.kind === kind);
  if (same) dismiss(same.id);
  const id = ++seq;
  toasts.push({ id, text, kind, action });
  if (toasts.length > 4) toasts.shift();
  const life = ms ?? (kind === "err" ? 8000 : action ? 10000 : 4000);
  if (life > 0) setTimeout(() => dismiss(id), life);
  return id;
}
export function dismiss(id) {
  const i = toasts.findIndex((t) => t.id === id);
  if (i >= 0) toasts.splice(i, 1);
}
toast.ok = (text, o) => toast(text, "ok", o);
toast.err = (text, o) => toast(text, "err", o);
// noticeRef: pengganti ref pesan sukses di halaman. Setiap pesan yang diisi tampil sebagai toast, jadi tetap terlihat
// walau pengguna sedang menggulir jauh dari bagian atas halaman.
export const noticeRef = () => ({ get value() { return ""; }, set value(v) { if (v) toast.ok(v); } });

// ---- deteksi server hidup kembali
let timer = null;
// Permintaan ringan tanpa data: jawaban apa pun dari backend (termasuk 404) berarti server hidup; 502-504 atau gagal
// jaringan berarti belum.
export async function probe() {
  if (net.probing) return;
  net.probing = true;
  try {
    const r = await fetch("/v1/ping", { cache: "no-store" });
    if (![502, 503, 504].includes(r.status)) markUp();
  } catch { /* masih putus */ } finally { net.probing = false; }
}
export function markDown() {
  if (net.serverDown) return;
  net.serverDown = true;
  if (!timer) timer = setInterval(() => { if (net.online) probe(); }, 5000);
}
export function markUp() {
  if (!net.serverDown) return;
  net.serverDown = false;
  clearInterval(timer); timer = null;
  toast.ok("Koneksi ke server pulih.", { action: { label: "Muat ulang data", run: () => { net.rev++; } } });
}

if (typeof window !== "undefined") {
  window.addEventListener("offline", () => { net.online = false; });
  window.addEventListener("online", () => { net.online = true; if (net.serverDown) probe(); else toast.ok("Koneksi internet pulih."); });
}
