<script setup>
import { computed, ref, watch } from "vue";
import { useRoute, useRouter } from "vue-router";
import { RefreshCw, ServerCrash, WifiOff } from "lucide-vue-next";
import { auth, ensureMe, enterDefaultHospital, logout, setMustChangeHandler, setUnauthorizedHandler, signOut } from "./api.js";
import { net, toast } from "./net.js";
import Feedback from "./components/Feedback.vue";

const router = useRouter(), route = useRoute();
setUnauthorizedHandler(() => {
  logout();
  const cur = router.currentRoute.value;
  if (cur.path !== "/login") {
    toast("Sesi Anda berakhir. Silakan masuk lagi.", "info");
    router.replace({ path: "/login", query: cur.path === "/ganti-sandi" ? {} : { next: cur.fullPath } });
  }
});
setMustChangeHandler(() => { if (router.currentRoute.value.path !== "/ganti-sandi") router.replace("/ganti-sandi"); });
// "Muat ulang data" setelah koneksi pulih merender ulang halaman. Halaman sesi dikecualikan: rekaman yang sedang
// berjalan tidak boleh terputus.
const viewKey = computed(() => (route.path.startsWith("/session") ? "sesi" : "v" + net.rev));

// Sudah login tetapi profil belum bisa dimuat (server mati / jaringan putus saat halaman dibuka): tahan tampilan di
// layar ini, jangan tampilkan halaman setengah jadi. Tersambung lagi = lanjut ke halaman yang dituju.
const waiting = computed(() => !!auth.token && !auth.me && route.path !== "/login");   // halaman login punya indikatornya sendiri
const busy = ref(false);
async function reconnect() {
  if (busy.value || !waiting.value) return;
  busy.value = true;
  try {
    await ensureMe();
    if (!auth.token) return router.replace("/login");        // token ternyata sudah tidak berlaku
    if (!auth.me) return;
    if (!auth.me.must_change_password) await enterDefaultHospital();
    await router.isReady();                                  // navigasi awal mungkin masih tertahan menunggu profil
    await router.replace({ path: route.path, query: route.query, force: true });   // jalankan lagi penjaga izin
  } finally { busy.value = false; }
}
watch(() => [net.serverDown, net.online], ([down, online]) => { if (!down && online) reconnect(); });
async function leave() { await signOut(); router.replace("/login"); }
</script>

<template>
  <div v-if="waiting" class="wait">
    <div class="card wait-card" role="alert">
      <component :is="net.online ? ServerCrash : WifiOff" :size="36" class="wait-ic" />
      <h1>{{ net.online ? "Tidak dapat terhubung ke server" : "Tidak ada koneksi internet" }}</h1>
      <p class="muted">{{ net.online ? "Server MedVoice sedang tidak dapat dihubungi. Halaman akan lanjut otomatis begitu tersambung kembali." : "Periksa jaringan Anda. Halaman akan lanjut otomatis begitu koneksi kembali." }}</p>
      <div class="wait-act">
        <button class="btn btn-primary" :disabled="busy" @click="reconnect"><RefreshCw :size="15" :class="{ spin: busy }" />{{ busy ? "Menyambung…" : "Coba lagi" }}</button>
        <button class="btn" @click="leave">Keluar</button>
      </div>
    </div>
  </div>
  <router-view v-else :key="viewKey" />
  <Feedback />
</template>

<style scoped>
.wait { height: 100%; display: grid; place-items: center; padding: 16px; background: var(--bg); }
.wait-card { max-width: 440px; padding: 32px; text-align: center; display: grid; gap: 12px; justify-items: center; }
.wait-card h1 { font-size: 18px; font-weight: 700; margin: 0; }
.wait-card p { margin: 0; }
.wait-ic { color: var(--danger); }
.wait-act { display: flex; gap: 8px; margin-top: 8px; }
.spin { animation: wait-spin .8s linear infinite; }
@keyframes wait-spin { to { transform: rotate(360deg); } }
</style>
