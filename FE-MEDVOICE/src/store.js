import { reactive } from "vue";

// Status UI lintas halaman (bukan data klinis): sesi yang sedang dikerjakan untuk tautan "Sesi Aktif" dan pasien berikutnya.
// unit: unit/poli dokter hari ini (dari antrean di database); notif: pemberitahuan lonceng + kapan terakhir dimuat.
// hospitalRev naik setiap superadmin berpindah rumah sakit: halaman admin dirender ulang agar memuat data RS yang baru.
// hospitalsRev naik saat daftar rumah sakit berubah (tambah, aktif/nonaktif): pemilih di sidebar memuat ulang.
export const app = reactive({ activeSessionId: null, navOpen: false, unit: "", notif: [], notifAt: 0, hospitalRev: 0, hospitalsRev: 0 });
