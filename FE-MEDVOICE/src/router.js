import { createRouter, createWebHashHistory } from "vue-router";
import { auth, can, canAdmin, ensureMe, homePath, mustChangePassword } from "./api.js";

// Hash history: StaticFiles(html=True) di /ui tidak punya fallback SPA, dan fragmen tidak terkirim ke server/log.
export const router = createRouter({
  history: createWebHashHistory(),
  routes: [
    { path: "/login", component: () => import("./views/LoginView.vue"), meta: { public: true } },
    { path: "/", redirect: "/queue" },
    { path: "/queue", component: () => import("./views/QueueView.vue") },
    { path: "/history", component: () => import("./views/HistoryView.vue") },
    { path: "/session/:id", component: () => import("./views/SessionView.vue") },
    { path: "/profil", component: () => import("./views/ProfileView.vue") },
    { path: "/ganti-sandi", component: () => import("./views/ForcePasswordView.vue") },
    { path: "/admin/:page", component: () => import("./views/AdminView.vue") },
    { path: "/platform/:rest(.*)*", redirect: "/admin/pengguna" },              // alamat lama: daftar RS kini di halaman Pengguna
    { path: "/:rest(.*)*", redirect: "/queue" },
  ],
});

router.beforeEach(async (to) => {
  if (auth.token && !auth.me) await ensureMe();             // profil gagal dimuat saat boot (gangguan sementara): coba lagi
  if (!to.meta.public && !auth.token) return { path: "/login", query: to.fullPath !== "/queue" ? { next: to.fullPath } : {} };
  if (!auth.token) return;
  if (!auth.me) return;                                     // gangguan sementara: App.vue menahan tampilan sampai profil termuat
  // Kata sandi sementara: hanya halaman ganti kata sandi yang bisa dibuka sampai diganti (server juga menolak fitur lain).
  if (mustChangePassword()) return to.path === "/ganti-sandi" ? undefined : "/ganti-sandi";
  if (to.path === "/login" || to.path === "/ganti-sandi") return homePath();
  // Penjaga UI menurut izin (server tetap menegakkan 403; ini hanya merapikan tampilan). Halaman tanpa izin dialihkan
  // ke halaman awal pengguna itu; "/profil" selalu boleh, jadi tidak ada pengalihan berputar.
  const need = to.path.startsWith("/admin") ? null : to.path === "/queue" ? "queue:view" : to.path === "/history" || to.path.startsWith("/session") ? "session:read" : null;
  if (to.path.startsWith("/admin") && !canAdmin()) return homePath();
  if (need && !can(need)) return homePath();
});
