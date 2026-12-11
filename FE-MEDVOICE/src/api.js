// Tidak ada API key/rahasia di sini. Token login hanya di sessionStorage tab ini (lihat restoreSession).
import { reactive } from "vue";
import { markDown, markUp, net } from "./net.js";

// hospital: ID rumah sakit tempat pengelola platform (superadmin) sedang bekerja. Superadmin selalu bekerja di dalam
// sebuah rumah sakit (dipilih di sidebar) sehingga semua menu tersedia; null hanya bila belum ada rumah sakit.
export const auth = reactive({ token: null, me: null, embed: false, hospital: null });

export class ApiError extends Error {
  // code: kode error backend (mis. AUTH_INVALID_CREDENTIALS); detail: pesan backend (sudah bahasa Indonesia).
  // status 0 = permintaan tidak sampai ke server (code NETWORK_ERROR atau TIMEOUT). requestId: untuk dilaporkan ke
  // tim teknis saat server error. retryAfter: detik sampai boleh mencoba lagi (429).
  constructor(status, detail, code, extra = {}) {
    super(detail || String(status)); this.status = status; this.detail = detail; this.code = code;
    this.requestId = extra.requestId; this.retryAfter = extra.retryAfter; this.gateway = !!extra.gateway;
  }
}
const GATEWAY = [502, 503, 504];
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));

let onUnauthorized = () => {};
export const setUnauthorizedHandler = (fn) => { onUnauthorized = fn; };
// Kata sandi sementara belum diganti: server menolak semua fitur selain profil, ganti kata sandi, dan logout.
let onMustChange = () => {};
export const setMustChangeHandler = (fn) => { onMustChange = fn; };

// platform: true = kirim tanpa konteks rumah sakit (untuk data milik platform: daftar RS, akun superadmin).
// timeout: batas waktu (ms); bawaan 30 detik, tanpa batas untuk unggahan berkas (body non-JSON). retry: berapa kali
// dicoba ulang bila permintaan tidak sampai ke server; bawaan 2 kali untuk GET (aman diulang), 0 untuk yang mengubah data
// supaya tidak ada aksi yang terkirim dua kali.
export async function api(path, opts = {}) {
  let { method = "GET", json, body, signal, platform = false, timeout, retry } = opts;
  const headers = {};
  const used = auth.token;                                   // token yang dipakai permintaan ini (bisa diganti di tengah jalan)
  if (used) headers.Authorization = "Bearer " + used;
  // Pengelola platform bekerja DI DALAM sebuah RS: server memperlakukan request sebagai pengelola penuh RS itu.
  if (auth.token && auth.hospital && !platform) headers["X-MedVoice-Hospital"] = auth.hospital;
  const upload = json === undefined && body != null;
  if (json !== undefined) { headers["Content-Type"] = "application/json"; body = JSON.stringify(json); }
  const tries = net.serverDown || !net.online ? 0 : retry ?? (method === "GET" ? 2 : 0);
  const limit = timeout ?? (upload ? 0 : 30000);
  let r, data;
  net.pending++;
  try {
    for (let i = 0; ; i++) {
      const ctl = new AbortController();
      let timedOut = false;
      const onAbort = () => ctl.abort();
      if (signal) { if (signal.aborted) ctl.abort(); else signal.addEventListener("abort", onAbort, { once: true }); }
      const t = limit ? setTimeout(() => { timedOut = true; ctl.abort(); }, limit) : null;
      try {
        r = await fetch("/v1" + path, { method, headers, body, signal: ctl.signal });
        data = null;
        try { data = await r.json(); } catch { /* badan kosong atau bukan JSON */ }
      } catch (e) {
        if (signal?.aborted) throw e;                          // dibatalkan pemanggil (mis. pindah halaman): bukan gangguan
        markDown();                                            // pita koneksi langsung tampil; percobaan ulang berjalan di belakang
        if (i < tries && !timedOut) { await sleep(500 * (i + 1)); continue; }
        throw new ApiError(0, timedOut ? "permintaan melebihi batas waktu" : "server tidak dapat dihubungi", timedOut ? "TIMEOUT" : "NETWORK_ERROR");
      } finally { clearTimeout(t); signal?.removeEventListener("abort", onAbort); }
      // 502-504 tanpa badan error dari backend = proxy tidak bisa menjangkau backend (sedang mati / restart).
      const gateway = GATEWAY.includes(r.status) && !(data && data.error);
      if (gateway) markDown(); else markUp();
      if (gateway && i < tries) { await sleep(500 * (i + 1)); continue; }
      break;
    }
  } finally { net.pending--; }
  if (!r.ok) {
    if (r.status === 401 && used) {
      // Token dipakai permintaan ini baru saja diperpanjang oleh permintaan lain (token lama dicabut server): ulangi
      // sekali dengan token baru. Aman untuk aksi apa pun, karena 401 berarti permintaan belum dijalankan.
      if (refreshing) await refreshing;
      if (auth.token && auth.token !== used && !opts.reissued) return api(path, { ...opts, reissued: true });
      if (auth.token === used) onUnauthorized();
    }
    if (r.status === 403 && data?.error?.code === "AUTH_PASSWORD_CHANGE_REQUIRED" && auth.me) { auth.me.must_change_password = true; onMustChange(); }
    // Backend (medvoice-server) membalas { error: { code, message, request_id } }; bentuk lama { detail } tetap diterima.
    const e = data && data.error && typeof data.error === "object" ? data.error : null;
    const detail = e ? e.message : data && typeof data.detail === "string" ? data.detail : "";
    throw new ApiError(r.status, detail, e ? e.code : undefined, {
      requestId: e?.request_id || r.headers.get("X-Request-ID") || undefined,
      retryAfter: Number(r.headers.get("Retry-After")) || undefined, gateway: GATEWAY.includes(r.status) && !e });
  }
  if (used) keepSessionAlive();
  // Backend membungkus respons sukses dalam { data, meta? }; buka amplopnya agar pemanggil menerima isinya langsung.
  if (data && typeof data === "object" && "data" in data && !("access_token" in data)) {
    return data.meta && data.data && typeof data.data === "object" && !Array.isArray(data.data) ? { ...data.data, meta: data.meta } : data.data;
  }
  return data;
}

// ---- sesi bergulir
// Selama pengguna aktif (ada permintaan yang berhasil) dan token sudah melewati separuh masa berlakunya, token ditukar
// dengan yang baru di latar belakang, supaya pengguna tidak terlempar keluar di tengah kerja. Pengguna yang diam sampai
// tokennya habis tetap harus login lagi, dan server mengakhiri sesi apa pun setelah SESSION_MAX_AGE sejak login.
let refreshing = null, refreshRefused = null;
function tokenTimes(t) {
  try { const p = JSON.parse(atob(t.split(".")[1].replace(/-/g, "+").replace(/_/g, "/"))); return p.exp && p.iat ? { iat: p.iat, exp: p.exp } : null; }
  catch { return null; }
}
function keepSessionAlive() {
  const used = auth.token;
  if (refreshing || !used || auth.embed || refreshRefused === used) return;
  const tm = tokenTimes(used);
  if (!tm) return;
  const left = tm.exp - Date.now() / 1000;
  if (left <= 0 || left > (tm.exp - tm.iat) / 2) return;
  refreshing = (async () => {
    try {
      const r = await fetch("/v1/auth/refresh", { method: "POST", headers: { Authorization: "Bearer " + used } });
      // Ditolak (batas umur sesi tercapai, token widget): jangan dicoba lagi untuk token ini; ia berjalan sampai habis.
      if (!r.ok) { refreshRefused = used; return; }
      const d = (await r.json()).data;
      if (d?.access_token && auth.token === used) { auth.token = d.access_token; store(auth.token); }
    } catch { /* jaringan: dicoba lagi pada permintaan berikutnya */ } finally { refreshing = null; }
  })();
}

// Token disimpan di sessionStorage (hanya tab ini, hilang saat tab ditutup) supaya muat ulang halaman tidak memaksa login ulang.
const KEY = "medvoice.token", HKEY = "medvoice.hospital";
const store = (t) => { try { t ? sessionStorage.setItem(KEY, t) : sessionStorage.removeItem(KEY); } catch { /* penyimpanan diblokir */ } };
const storeHospital = (h) => { try { h ? sessionStorage.setItem(HKEY, h) : sessionStorage.removeItem(HKEY); } catch { /* penyimpanan diblokir */ } };

// setHospital: pengelola platform memilih rumah sakit tempat ia bekerja. Profil dimuat ulang karena izin efektifnya
// mengikuti RS itu (ia memegang seluruh izin rumah sakit di sana). Gagal = pilihan dibatalkan.
export async function setHospital(id) {
  const prev = auth.hospital;
  auth.hospital = id || null;
  try { auth.me = await api("/me"); storeHospital(auth.hospital); }
  catch (e) { auth.hospital = prev; throw e; }
}

// enterDefaultHospital: superadmin yang belum memilih rumah sakit langsung masuk ke rumah sakit pertama (yang aktif
// lebih dulu), supaya semua menu langsung tersedia seperti admin di SIMRS. Tanpa rumah sakit sama sekali: tetap di platform.
export async function enterDefaultHospital() {
  if (!can("hospital:manage") || auth.hospital || auth.embed) return;
  try {
    const list = (await api("/platform/hospitals", { platform: true })).items || [];
    const pick = list.find((h) => h.active) || list[0];
    if (pick) await setHospital(pick.id);
  } catch { /* daftar RS gagal dimuat: menu platform tetap bisa dipakai */ }
}

export async function restoreSession() {
  let t = null;
  try { t = sessionStorage.getItem(KEY); } catch { /* diblokir */ }
  if (!t) return;
  auth.token = t;
  try { auth.hospital = sessionStorage.getItem(HKEY) || null; } catch { /* diblokir */ }
  await ensureMe();
  await enterDefaultHospital();
}

// ensureMe memuat profil bila belum ada. Hanya 401 (token ditolak) yang mengakhiri sesi; gangguan sementara
// (terlalu banyak permintaan, jaringan, server mati) membiarkan token dan pilihan rumah sakit, lalu dicoba lagi nanti.
export async function ensureMe() {
  if (!auth.token || auth.me) return;
  try { auth.me = await api("/me"); } catch (e) {
    if (!(e instanceof ApiError)) return;
    if (e.status === 401) return logout();
    // Rumah sakit tersimpan sudah tidak sah (dihapus, atau akun bukan lagi pengelola platform): kembali tanpa konteks.
    if ((e.status === 403 || e.status === 404) && auth.hospital) {
      auth.hospital = null; storeHospital(null);
      try { auth.me = await api("/me"); } catch (e2) { if (e2 instanceof ApiError && e2.status === 401) logout(); }
    }
  }
}

export async function login(username, password) {
  const d = await api("/auth/login", { method: "POST", json: { username, password } });
  auth.token = d.access_token;
  store(auth.token);
  auth.me = await api("/me");
  if (!auth.me.must_change_password) await enterDefaultHospital();
}

// Kata sandi sementara (dari admin/reset) wajib diganti dulu; router menahan pengguna di halaman ganti kata sandi.
export const mustChangePassword = () => !!auth.me?.must_change_password;
// Hak akses: server memeriksa IZIN (mis. "soap:approve") di tiap endpoint; /me mengembalikan izin efektif pengguna dan
// UI menampilkan menu/tombol menurut daftar itu. Nama peran tidak pernah dipakai untuk memutuskan akses.
export const can = (perm) => !!auth.me?.permissions?.includes(perm);
export const isSuperadmin = () => can("hospital:manage");                          // pengelola platform
// Halaman bagian admin yang boleh dibuka pengguna ini, urut tampil di menu. `page` = segmen /admin/<page>.
// Setiap menu punya izinnya sendiri (seperti di SIMRS); superadmin memegang semuanya di rumah sakit yang ia pilih.
export const adminPages = () => [
  { page: "pengguna", label: "Pengguna", show: can("user:manage") },
  { page: "peran", label: "Role & Izin", show: can("role:manage") },
  { page: "antrean", label: "Antrean & Unit", show: can("visit:manage") },
  { page: "integrasi", label: "Integrasi SIMRS", show: can("integration:manage") },
  { page: "pengaturan", label: "Pengaturan", show: can("settings:manage") },
  { page: "audit", label: "Log Audit", show: can("audit:read") },
  { page: "rumah-sakit", label: "Rumah Sakit", show: can("hospital:manage") },
  { page: "sistem", label: "Status Sistem", show: can("system:read") },
].filter((x) => x.show);
export const canAdmin = () => adminPages().length > 0;
export const homePath = () => (can("queue:view") ? "/queue" : canAdmin() ? "/admin/" + adminPages()[0].page : "/profil");
// Label izin untuk tampilan (profil). Sumber resminya tabel account.permission di server; ini hanya teks UI.
export const PERM_LABEL = {
  "queue:view": "Melihat antrean", "session:record": "Merekam konsultasi", "session:read": "Melihat sesi sendiri",
  "soap:edit": "Mengedit SOAP & kode", "soap:approve": "Menyetujui SOAP", "soap:submit": "Mengirim SOAP ke SIMRS",
  "visit:manage": "Mengelola antrean & unit", "user:manage": "Mengelola pengguna", "role:manage": "Mengelola peran & izin",
  "integration:manage": "Mengelola integrasi SIMRS", "settings:manage": "Mengelola pengaturan", "audit:read": "Melihat log audit",
  "hospital:manage": "Mengelola rumah sakit", "system:read": "Melihat status sistem",
};
export const ROLE_LABEL = { dokter: "Dokter", admin: "Admin RS", superadmin: "Superadmin" };

// logout: bersihkan sesi di tab ini saja (dipakai saat server sudah menolak token).
export function logout() { auth.token = null; auth.me = null; auth.hospital = null; store(null); storeHospital(null); }
// signOut: cabut token di server dulu supaya tidak bisa dipakai lagi, baru bersihkan sesi lokal. Gagal jaringan tidak menahan keluar.
export async function signOut() {
  const t = auth.token;
  logout();
  if (!t) return;
  try { await fetch("/v1/auth/logout", { method: "POST", headers: { Authorization: "Bearer " + t } }); } catch { /* token tetap kedaluwarsa sendiri */ }
}
// Lupa kata sandi: server selalu menjawab sukses (tidak membocorkan apakah akun ada); admin RS yang memutuskan.
export const requestPasswordReset = (username) => api("/auth/password-reset-requests", { method: "POST", json: { username } });

const ERR = {
  invalid_credentials: "Akun atau kata sandi salah.", rate_limited: "Terlalu banyak percobaan. Coba lagi sebentar lagi.",
  forbidden: "Role Anda tidak memiliki izin untuk aksi ini.",
  ai_unavailable: "Layanan AI sedang tidak aktif, jadi pencarian kode dan pemrosesan otomatis belum bisa dipakai. Kode saran tetap bisa diterima dan SOAP tetap bisa diisi manual.",
  role_name_taken: "Kode role sudah dipakai di rumah sakit ini.", role_name_invalid: "Kode role: huruf kecil, angka, atau garis bawah, diawali huruf (2-40 karakter).",
  role_label_taken: "Nama tampilan role sudah dipakai di rumah sakit ini.", role_in_use: "Role masih dipakai pengguna; pindahkan mereka ke role lain dulu.",
  role_system_locked: "Role bawaan tidak dapat diubah atau dihapus.",
  hospital_context_forbidden: "Hanya pengelola platform yang dapat bekerja di rumah sakit lain.",
  role_escalation: "Anda tidak dapat memberikan izin administratif yang tidak Anda miliki.",
  account_locked: "Akun terkunci sementara karena terlalu banyak percobaan masuk yang gagal. Coba lagi nanti atau hubungi admin.",
  password_change_required: "Kata sandi sementara harus diganti terlebih dahulu.",
  consent_required: "Persetujuan pasien wajib sebelum merekam.", session_not_recording: "Sesi ini sudah tidak merekam.",
  session_not_editable: "Sesi sudah disetujui dan tidak bisa diedit.", flagged_not_acknowledged: "Ada kalimat bertanda; centang konfirmasi peninjauan.",
  soap_kosong: "SOAP masih kosong.", simrs_submit_failed: "SIMRS menolak/tidak merespons. Coba kirim ulang.",
  not_latest_version: "Ada versi SOAP yang lebih baru. Muat ulang halaman.", monthly_quota_exceeded: "Kuota bulanan terlampaui.",
  patient_access_denied: "Dokter tidak berhak atas pasien ini.", code_not_in_terminology: "Kode tidak ada di tabel terminologi.",
  session_expired: "Sesi login sudah mencapai batas waktu. Silakan masuk lagi.",
  user_in_use: "Akun sudah pernah dipakai atau punya riwayat kerja, jadi tidak bisa dihapus. Nonaktifkan saja.",
  session_not_found: "Sesi tidak ditemukan atau bukan milik Anda.", audio_too_large: "File audio terlalu besar.",
  unsupported_audio_type: "Format audio tidak didukung.",
  admin_required: "Hanya admin RS yang boleh membuka halaman ini.", user_not_found: "Pengguna tidak ditemukan.",
  email_invalid: "Format email tidak valid.", nip_invalid: "NIP hanya boleh huruf/angka/titik/strip (3-40 karakter).",
  identity_required: "Isi email atau NIP (dipakai untuk login).", username_invalid: "Nama pengguna tidak valid.",
  email_taken: "Email ini sudah dipakai akun lain.", nip_taken: "NIP ini sudah dipakai akun lain.",
  username_taken: "Nama pengguna sudah dipakai di RS ini.", simrs_user_id_taken: "ID dokter di SIMRS sudah dipakai di RS ini.",
  role_invalid: "Peran tidak valid.", password_too_short: "Kata sandi minimal 5 karakter.",
  password_unchanged: "Kata sandi baru harus berbeda dari yang lama.", current_password_wrong: "Kata sandi saat ini salah.",
  cannot_modify_self: "Anda tidak bisa menonaktifkan atau menurunkan peran akun Anda sendiri.",
  last_admin: "Setiap RS harus punya minimal satu admin aktif.", use_profile: "Ubah kata sandi sendiri lewat tab Profil Saya.",
  webhook_url_invalid: "URL webhook tidak valid (harus http/https, tanpa user:password).",
  origin_invalid: "Origin harus berbentuk https://host[:port] tanpa path.", adapter_unknown: "Adapter tidak dikenal.",
  key_not_found: "Kunci tidak ditemukan atau sudah dicabut.",
  superadmin_required: "Hanya superadmin yang boleh membuka halaman ini.", clinical_role_required: "Peran ini tidak punya akses data klinis.",
  hospital_not_found: "Rumah sakit tidak ditemukan.", hospital_name_taken: "Nama rumah sakit sudah dipakai.",
  status_invalid: "Filter status tidak valid.", group_invalid: "Filter jenis tidak valid.",
  consult_invalid_date: "Tanggal tidak valid (format YYYY-MM-DD).",
  consult_invalid_date_range: "Tanggal awal tidak boleh setelah tanggal akhir.",
  consult_date_range_too_long: "Rentang tanggal maksimal 366 hari.",
  tenant_invalid_period_anchor: "Label periode hanya boleh huruf dan spasi, 3-60 karakter, diawali huruf.",
  submission_not_found: "Data pengiriman tidak ditemukan.", already_submitted: "SOAP ini sudah berhasil terkirim; tidak dikirim dua kali.",
  not_approved: "SOAP belum disetujui dokter, jadi belum boleh dikirim.",
  hospital_name_invalid: "Nama RS: huruf kecil, angka, dan tanda strip, 3-60 karakter (mis. rs-harapan-bandung).",
};
// Kode backend huruf besar (AUTH_INVALID_CREDENTIALS) dicocokkan ke kunci ERR (invalid_credentials); bila tidak ada, pakai pesan backend.
const codeKey = (c) => (c ? String(c).toLowerCase() : "");
const cap = (s) => (s ? s.charAt(0).toUpperCase() + s.slice(1) + (/[.!?]$/.test(s) ? "" : ".") : "");
// Kode singkat untuk dilaporkan ke tim teknis: 8 karakter pertama ID permintaan (tercatat di log server dan Sentry).
const ref = (e) => (e.requestId ? ` (kode laporan: ${String(e.requestId).slice(0, 8)})` : "");
// errText: pesan untuk pengguna dari error apa pun. Urutannya: kode backend yang dikenal, lalu jenis gangguan (jaringan,
// batas waktu, server), lalu pesan backend apa adanya.
export const errText = (e) => {
  if (!e) return "Terjadi kesalahan.";
  if (!(e instanceof ApiError)) return e.name === "AbortError" ? "Permintaan dibatalkan." : "Terjadi kesalahan pada tampilan. Muat ulang halaman bila berlanjut.";
  const k = codeKey(e.code);
  const known = ERR[k] || ERR[k.replace(/^auth_/, "")] || ERR[e.detail];
  if (e.status === 0) {
    if (typeof navigator !== "undefined" && !navigator.onLine) return "Tidak ada koneksi internet. Periksa jaringan Anda lalu coba lagi.";
    return e.code === "TIMEOUT" ? "Server terlalu lama merespons. Coba lagi sebentar lagi." : "Server tidak dapat dihubungi. Periksa jaringan Anda lalu coba lagi.";
  }
  if (e.status === 429 && e.retryAfter) return `Terlalu banyak permintaan. Coba lagi dalam ${e.retryAfter} detik.`;
  if (known) return known;
  if (e.gateway) return "Server sedang tidak tersedia. Coba lagi sebentar lagi.";
  if (e.status === 429) return "Terlalu banyak permintaan. Coba lagi sebentar lagi.";
  if (e.status === 413) return "Data yang dikirim terlalu besar.";
  if (e.status >= 500) return (e.detail && k !== "internal_error" && k !== "internal" ? cap(e.detail) : "Terjadi gangguan pada server. Coba lagi sebentar lagi.") + ref(e);
  if (e.status === 403 && !e.detail) return ERR.forbidden;
  if (e.status === 404 && !e.detail) return "Data tidak ditemukan.";
  return cap(e.detail) || "Terjadi kesalahan.";
};
