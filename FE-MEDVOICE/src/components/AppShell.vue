<script setup>
import { computed, onMounted, ref, watch } from "vue";
import { useRoute, useRouter } from "vue-router";
import { Activity, Bell, Building2, CalendarDays, Moon, Sun, ChevronRight, History, LayoutGrid, LogOut, Menu, Mic, ScrollText, Search, ShieldCheck, SlidersHorizontal, Stethoscope, UserRound, Users, Link2 } from "lucide-vue-next";
import { ROLE_LABEL, adminPages, api, auth, can, canAdmin, homePath, isSuperadmin, setHospital, signOut } from "../api.js";
import { app } from "../store.js";
import { toast } from "../net.js";
import { initials } from "../format.js";
import { theme, toggleTheme } from "../theme.js";
import Logo from "./Logo.vue";

const props = defineProps({
  title: String, crumb: String, unit: { type: String, default: "" },
  search: { type: Boolean, default: true }, query: { type: String, default: "" }, bare: Boolean,
});
const emit = defineEmits(["update:query"]);
const route = useRoute(), router = useRouter();
const q = ref(props.query);
const bell = ref(false);
watch(() => props.query, (v) => { q.value = v; });
watch(() => route.fullPath, () => { app.navOpen = false; });
watch(() => app.hospitalsRev, () => loadHospitals());

// Menu mengikuti IZIN pengguna (dari /me), bukan nama perannya: peran buatan rumah sakit otomatis mendapat menu yang
// sesuai. Server tetap menolak (403) apa pun di luar izin.
const nav = computed(() => [
  ...(can("queue:view") ? [{ to: "/queue", icon: LayoutGrid, label: "Antrean Pasien", on: route.path === "/queue" }] : []),
  ...(can("session:record") ? [{ to: app.activeSessionId ? `/session/${app.activeSessionId}` : can("queue:view") ? "/queue" : "/history", icon: Mic, label: "Sesi Aktif", on: route.path.startsWith("/session"),
    // Belum ada sesi yang sedang dikerjakan: beri tahu caranya, jangan diam saja.
    hint: app.activeSessionId ? "" : can("queue:view") ? "Belum ada sesi aktif. Pilih pasien di Antrean Pasien lalu tekan Mulai, atau buat Sesi Manual." : "Belum ada sesi aktif. Buka salah satu sesi dari Riwayat Sesi." }] : []),
  ...(can("session:read") ? [{ to: "/history", icon: History, label: "Riwayat Sesi", on: route.path === "/history" }] : []),
  { to: "/profil", icon: UserRound, label: "Profil Saya", on: route.path === "/profil" },
]);
const ICON = { pengguna: Users, peran: ShieldCheck, antrean: CalendarDays, integrasi: Link2, pengaturan: SlidersHorizontal, audit: ScrollText, "rumah-sakit": Building2, sistem: Activity };
const admin = computed(() => adminPages().map((x) => ({ to: "/admin/" + x.page, icon: ICON[x.page], label: x.label, on: route.path === "/admin/" + x.page })));

// Pengelola platform: pilih rumah sakit sebagai konteks kerja. Di dalam RS ia bisa melakukan semua yang bisa dilakukan
// pengelola RS itu (pengguna, peran, antrean, integrasi, pengaturan, audit); "Platform" = kembali mengelola platform.
const hospitals = ref([]), ctxErr = ref("");
async function loadHospitals() {
  if (!isSuperadmin() || props.bare) return;
  try { hospitals.value = (await api("/platform/hospitals", { platform: true })).items; } catch { /* daftar RS tidak wajib untuk halaman ini */ }
}
async function switchHospital(e) {
  ctxErr.value = "";
  try {
    await setHospital(e.target.value || null);
    Object.assign(app, { activeSessionId: null, unit: "", notif: [], notifAt: 0, hospitalRev: (app.hospitalRev || 0) + 1 });
    if (route.path.startsWith("/session")) await router.replace(homePath());   // sesi milik RS sebelumnya
    loadNotif();
  } catch { ctxErr.value = "Tidak bisa berpindah rumah sakit."; e.target.value = auth.hospital || ""; }
}

// Unit di sidebar: dari antrean dokter hari ini (database); kosong = kotaknya tidak ditampilkan.
const unitName = computed(() => props.unit || app.unit);

// Lonceng: pemberitahuan dari data nyata, dimuat paling sering semenit sekali.
//   izin user:manage : permintaan atur ulang kata sandi yang menunggu (client-nya sendiri)
//   izin queue:view  : SOAP yang menunggu review (sekaligus mengisi unit hari ini)
async function loadNotif() {
  if (props.bare || auth.embed || !auth.token || Date.now() - app.notifAt < 60000) return;
  app.notifAt = Date.now();
  const out = [];
  if (can("user:manage")) {
    try { const r = await api("/admin/users/password-reset-requests"); if (r.total) out.push({ text: `${r.total} permintaan atur ulang kata sandi menunggu`, to: "/admin/pengguna" }); } catch { /* lonceng tidak boleh mengganggu halaman */ }
  }
  if (can("queue:view")) {
    try {
      const q = await api("/queue");
      app.unit = q.unit || "";
      if (q.stats?.review) out.push({ text: `${q.stats.review} SOAP menunggu review`, to: "/history" });
    } catch { /* idem */ }
  }
  app.notif = out;
}
onMounted(() => { loadNotif(); loadHospitals(); });

function submit() {
  if (route.path === "/queue") return;                       // antrean menyaring langsung
  router.push({ path: "/history", query: q.value ? { q: q.value } : {} });
}
async function out() { await signOut(); Object.assign(app, { activeSessionId: null, unit: "", notif: [], notifAt: 0 }); router.replace("/login"); }
</script>

<template>
  <div v-if="bare" class="bare"><slot /></div>
  <div v-else class="shell">
    <div v-if="app.navOpen" class="scrim" @click="app.navOpen = false" />
    <aside class="side no-print" :class="{ open: app.navOpen }">
      <div class="brand"><Logo dark /></div>
      <label v-if="isSuperadmin() && !bare" class="ctx">
        <span class="cap">Rumah sakit</span>
        <select :value="auth.hospital || ''" aria-label="Pilih rumah sakit tempat bekerja" @change="switchHospital">
          <option v-if="!auth.hospital" value="" disabled>Belum ada rumah sakit</option>
          <option v-for="h in hospitals" :key="h.id" :value="h.id">{{ h.name }}{{ h.active ? "" : " (nonaktif)" }}</option>
        </select>
        <span v-if="ctxErr" class="cap" role="alert">{{ ctxErr }}</span>
      </label>
      <div v-if="unitName" class="unit">
        <Stethoscope :size="18" class="unit-ic" />
        <div><div class="cap">Unit hari ini</div><div class="unit-name">{{ unitName }}</div></div>
      </div>
      <nav>
        <router-link v-for="n in nav" :key="n.label" :to="n.to" class="nav" :class="{ on: n.on }" @click="n.hint && toast(n.hint)"><component :is="n.icon" :size="20" />{{ n.label }}</router-link>
        <div v-if="canAdmin()" class="sect">{{ isSuperadmin() ? "ADMINISTRASI" : "ADMIN RS" }}</div>
        <router-link v-for="n in canAdmin() ? admin : []" :key="n.label" :to="n.to" class="nav" :class="{ on: n.on }"><component :is="n.icon" :size="20" />{{ n.label }}</router-link>
      </nav>
      <div class="me">
        <span class="avatar lg me-av">{{ initials(auth.me?.display_name) }}</span>
        <div class="me-t"><div class="me-n">{{ auth.me?.display_name }}</div><div class="cap">{{ auth.me?.role_label || ROLE_LABEL[auth.me?.role] || auth.me?.title || "Dokter" }}</div></div>
        <button class="ic" title="Keluar" aria-label="Keluar" @click="out"><LogOut :size="18" /></button>
      </div>
    </aside>

    <div class="main">
      <header class="top no-print">
        <button class="ic burger" aria-label="Menu" @click="app.navOpen = !app.navOpen"><Menu :size="20" /></button>
        <div class="ttl">
          <div class="crumb">{{ crumb }}</div>
          <h1 class="h1">{{ title }}</h1>
        </div>
        <div class="mid"><slot name="center" /></div>
        <form v-if="search" class="search" @submit.prevent="submit">
          <Search :size="16" />
          <input v-model="q" placeholder="Cari pasien, no. RM…" aria-label="Cari pasien" @input="emit('update:query', q)" />
        </form>
        <button class="ic bell" :title="theme.dark ? 'Mode terang' : 'Mode gelap'" :aria-label="theme.dark ? 'Beralih ke mode terang' : 'Beralih ke mode gelap'" :aria-pressed="theme.dark" @click="toggleTheme">
          <Sun v-if="theme.dark" :size="18" /><Moon v-else :size="18" />
        </button>
        <div class="bellwrap">
          <button class="ic bell" :aria-label="app.notif.length ? `Notifikasi (${app.notif.length})` : 'Notifikasi'" @click="bell = !bell"><Bell :size="18" /><i v-if="app.notif.length" class="dot" /></button>
          <div v-if="bell" class="pop card" @click="bell = false">
            <router-link v-for="n in app.notif" :key="n.to" :to="n.to" class="notif">{{ n.text }}</router-link>
            <span v-if="!app.notif.length">Tidak ada notifikasi.</span>
          </div>
        </div>
      </header>
      <main class="content"><slot /></main>
    </div>
  </div>
</template>

<style scoped>
.shell { display: grid; grid-template-columns: var(--sidebar-w) 1fr; height: 100%; }
.bare { height: 100%; }
.side { background: #2a1a6b; color: #fff; border-right: 0; display: flex; flex-direction: column; padding: 16px; gap: 14px; min-height: 0; }
.brand { padding: 4px 8px 4px; }
.ctx { display: grid; gap: 4px; padding: 10px 12px; border: 1px solid rgba(255, 255, 255, .16); border-radius: 10px; background: rgba(255, 255, 255, .05); }
.ctx select { width: 100%; height: 32px; border-radius: 8px; border: 1px solid rgba(255, 255, 255, .25); background: #3a2885; color: #fff; font-weight: 600; font-size: 13px; padding: 0 8px; }
.unit { display: flex; align-items: center; gap: 10px; padding: 10px 12px; border: 1px solid var(--border); border-radius: 10px; }
.unit-ic { color: var(--purple-600); flex: none; }
.cap { font-size: 11px; color: var(--subtle); line-height: 1.2; }
.unit-name { font-weight: 600; font-size: 14px; }
nav { display: flex; flex-direction: column; gap: 4px; flex: 1; overflow-y: auto; }
.nav { display: flex; align-items: center; gap: 12px; height: 40px; padding: 0 12px; border-radius: 10px; color: var(--muted); font-weight: 500; }
.nav:hover { background: var(--bg); }
.nav.on { background: var(--purple-100); color: var(--purple-700); font-weight: 600; }
.nav.on svg { color: var(--purple-600); }
.sect { margin: 18px 12px 6px; font-size: 11px; font-weight: 600; letter-spacing: .06em; color: var(--subtle); }
.me-av { background: linear-gradient(135deg, #9b7fe8 0%, #4c33b0 71%); color: #fff; font-size: 13px; font-weight: 600; }
.me { display: flex; align-items: center; gap: 10px; padding-top: 12px; border-top: 1px solid var(--border); }
.me-t { flex: 1; min-width: 0; } .me-n { font-weight: 600; font-size: 13px; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
.ic { display: inline-grid; place-items: center; width: 36px; height: 36px; border-radius: var(--radius-sm); border: 0; background: transparent; color: var(--muted); }
.ic:hover { background: var(--bg); }
/* Sidebar selalu ungu + teks putih, sama di mode terang maupun gelap. */
.side .unit { border-color: rgba(255, 255, 255, .16); background: rgba(255, 255, 255, .05); }
.side .unit-ic, .side .unit-name, .side .me-n { color: #fff; }
.side .cap { color: rgba(255, 255, 255, .72); }
.side .nav { color: #d9d0fb; font-weight: 600; }
.side .nav:hover { background: rgba(255, 255, 255, .09); color: #fff; }
.side .nav.on, .side .nav.on:hover { background: #7a5ce0; color: #fff; box-shadow: 0 6px 18px rgba(122, 92, 224, .45); }
.side .nav.on svg { color: #fff; }
.side .sect { color: rgba(255, 255, 255, .7); }
.side .me { border-top-color: rgba(255, 255, 255, .22); }
.side .me-av { background: rgba(255, 255, 255, .2); }
.side .ic { color: #fff; }
.side .ic:hover { background: rgba(255, 255, 255, .18); }

.main { display: flex; flex-direction: column; min-width: 0; min-height: 0; }
.top { height: var(--topbar-h); flex: none; display: flex; align-items: center; gap: 20px; padding: 0 28px 0 28px; background: var(--surface); border-bottom: 1px solid var(--border); }
.ttl { min-width: 0; } .crumb { font-size: 12px; color: var(--subtle); line-height: 1.2; min-height: 14px; }
.mid { flex: 1; min-width: 0; display: flex; justify-content: center; }
.search { display: flex; align-items: center; gap: 8px; width: 300px; height: 40px; padding: 0 12px; border: 1px solid var(--border); border-radius: var(--radius-sm); background: var(--bg); color: var(--subtle); margin-left: auto; }
.search input { flex: 1; border: 0; outline: 0; background: transparent; min-width: 0; color: var(--ink); }
.mid:not(:empty) + .search { margin-left: 0; }
.bell { border: 1px solid var(--border); }
.bellwrap { position: relative; } .bell { position: relative; } .dot { position: absolute; top: 7px; right: 8px; width: 8px; height: 8px; border-radius: 50%; background: var(--danger); }
.notif { display: block; padding: 6px 0; color: var(--ink); font-weight: 600; } .notif:hover { color: var(--purple-600); } .pop { position: absolute; right: 0; top: 44px; padding: 12px 16px; white-space: nowrap; box-shadow: var(--shadow-pop); z-index: 20; color: var(--muted); }
.content { flex: 1; min-height: 0; overflow-y: auto; padding: 24px 28px 28px; }
.burger { display: none; }
.scrim { display: none; }

@media (max-width: 960px) {
  .shell { grid-template-columns: 1fr; }
  .side { position: fixed; inset: 0 auto 0 0; width: var(--sidebar-w); z-index: 40; transform: translateX(-100%); transition: transform .2s; }
  .side.open { transform: none; box-shadow: var(--shadow-pop); }
  .scrim { display: block; position: fixed; inset: 0; background: rgba(14, 26, 46, .4); z-index: 30; }
  .burger { display: inline-grid; margin-left: -8px; }
  .top { padding: 0 16px; gap: 12px; } .content { padding: 16px; } .search { display: none; } .mid { display: none; }
}
</style>
