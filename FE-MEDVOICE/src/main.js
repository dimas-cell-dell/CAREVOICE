import { createApp } from "vue";
import "@fontsource-variable/inter";
import "./theme.js";
import "./styles/tokens.css";
import "./styles/base.css";
import "./styles/admin.css";
import { api, auth, restoreSession } from "./api.js";
import App from "./App.vue";
import { router } from "./router.js";
import { ApiError, errText } from "./api.js";
import { net, toast } from "./net.js";

// Jaring pengaman: error yang lolos dari penanganan halaman tetap diberitahukan ke pengguna (dan tercatat di konsol).
function report(e) {
  if (e && e.name === "AbortError") return;
  console.error(e);
  // Gangguan koneksi sudah ditampilkan pita koneksi; tidak perlu toast kedua.
  if (e instanceof ApiError && (e.status === 0 || e.gateway || e.status === 401)) return;
  toast.err(errText(e));
}
window.addEventListener("unhandledrejection", (ev) => { report(ev.reason); ev.preventDefault(); });
// Berkas halaman gagal dimuat: biasanya karena aplikasi baru saja diperbarui (berkas lama sudah tidak ada) atau jaringan putus.
router.onError((e, to) => {
  if (!/dynamically imported module|Importing a module script failed|Unable to preload CSS/i.test(String(e && e.message))) return report(e);
  let once = false;
  try { once = sessionStorage.getItem("medvoice.reloaded") === to.fullPath; sessionStorage.setItem("medvoice.reloaded", to.fullPath); } catch { /* penyimpanan diblokir */ }
  if (net.online && !once) { location.hash = "#" + to.fullPath; location.reload(); return; }
  toast.err("Halaman gagal dimuat. Periksa koneksi Anda lalu muat ulang.", { ms: 0, action: { label: "Muat ulang", run: () => location.reload() } });
});
router.afterEach(() => { try { sessionStorage.removeItem("medvoice.reloaded"); } catch { /* idem */ } });

// Mode widget: token + sesi dari fragmen URL (#session=..&token=..; fragmen tidak dikirim ke server/log).
async function bootFromHash() {
  const h = new URLSearchParams(location.hash.replace(/^#/, ""));
  if (!h.get("token") || !h.get("session")) return restoreSession();
  auth.token = h.get("token");
  auth.embed = new URLSearchParams(location.search).get("embed") === "1";
  history.replaceState(null, "", location.pathname + location.search + "#/session/" + encodeURIComponent(h.get("session")));
  try { auth.me = await api("/me"); } catch { auth.token = null; }
}

bootFromHash().finally(() => {
  const vue = createApp(App);
  vue.config.errorHandler = report;
  vue.use(router).mount("#app");
});
