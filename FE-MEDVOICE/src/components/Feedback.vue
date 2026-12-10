<script setup>
// Umpan balik global, dipasang sekali di App.vue: garis memuat, pita koneksi (internet putus / server tidak terjangkau),
// dan tumpukan toast (berhasil, gagal, info).
import { onUnmounted, ref, watch } from "vue";
import { AlertTriangle, CheckCircle2, Info, RefreshCw, WifiOff, X } from "lucide-vue-next";
import { dismiss, net, probe, toasts } from "../net.js";

// Garis memuat baru tampil bila permintaan berjalan lebih dari 350 ms, supaya tidak berkedip pada permintaan cepat.
const loading = ref(false);
let t = null;
watch(() => net.pending, (n) => {
  clearTimeout(t);
  if (n > 0) t = setTimeout(() => { loading.value = true; }, 350);
  else loading.value = false;
});
onUnmounted(() => clearTimeout(t));
const ICON = { ok: CheckCircle2, err: AlertTriangle, info: Info };
function act(x) { x.action.run(); dismiss(x.id); }
</script>

<template>
  <Teleport to="body">
    <div v-if="loading" class="fb-bar no-print" role="progressbar" aria-label="Memuat" />

    <div v-if="!net.online" class="fb-conn no-print" role="alert">
      <WifiOff :size="16" /><span>Tidak ada koneksi internet. Perubahan belum bisa disimpan sampai koneksi kembali.</span>
    </div>
    <div v-else-if="net.serverDown" class="fb-conn no-print" role="alert">
      <AlertTriangle :size="16" /><span>Server tidak dapat dihubungi. Mencoba menyambung kembali…</span>
      <button class="fb-retry" :disabled="net.probing" @click="probe"><RefreshCw :size="14" :class="{ spin: net.probing }" />Coba sekarang</button>
    </div>

    <div class="fb-toasts no-print" aria-live="polite">
      <TransitionGroup name="fb">
        <div v-for="x in toasts" :key="x.id" class="fb-toast" :class="x.kind" :role="x.kind === 'err' ? 'alert' : 'status'">
          <component :is="ICON[x.kind] || Info" :size="18" class="fb-ic" />
          <span class="fb-text">{{ x.text }}</span>
          <button v-if="x.action" class="fb-act" @click="act(x)">{{ x.action.label }}</button>
          <button class="fb-x" aria-label="Tutup pemberitahuan" @click="dismiss(x.id)"><X :size="15" /></button>
        </div>
      </TransitionGroup>
    </div>
  </Teleport>
</template>

<style scoped>
.fb-bar { position: fixed; top: 0; left: 0; right: 0; height: 3px; z-index: 300; overflow: hidden; background: var(--purple-100); }
.fb-bar::after { content: ""; position: absolute; inset: 0; width: 40%; background: var(--purple-600); animation: fb-slide 1.1s ease-in-out infinite; }
@keyframes fb-slide { from { transform: translateX(-100%); } to { transform: translateX(250%); } }

.fb-conn { position: fixed; top: 10px; left: 50%; transform: translateX(-50%); z-index: 290; display: flex; align-items: center; gap: 10px; max-width: calc(100vw - 24px);
  padding: 10px 14px; border-radius: 999px; background: #3b1212; color: #fff; font-size: 13px; font-weight: 600; box-shadow: var(--shadow-pop); }
.fb-retry { display: inline-flex; align-items: center; gap: 6px; height: 28px; padding: 0 10px; border-radius: 999px; border: 1px solid rgba(255, 255, 255, .4); background: transparent; color: #fff; font-weight: 600; font-size: 12px; white-space: nowrap; }
.fb-retry:hover:not(:disabled) { background: rgba(255, 255, 255, .14); }
.spin { animation: fb-spin .8s linear infinite; }
@keyframes fb-spin { to { transform: rotate(360deg); } }

.fb-toasts { position: fixed; right: 20px; bottom: 20px; z-index: 280; display: flex; flex-direction: column; gap: 10px; width: min(400px, calc(100vw - 32px)); pointer-events: none; }
.fb-toast { pointer-events: auto; display: flex; align-items: flex-start; gap: 10px; padding: 12px 12px 12px 14px; border-radius: 12px; background: var(--surface); color: var(--ink);
  border: 1px solid var(--border); border-left: 4px solid var(--purple-600); box-shadow: var(--shadow-pop); font-size: 13.5px; line-height: 1.4; }
.fb-toast.ok { border-left-color: var(--success, #16a34a); } .fb-toast.ok .fb-ic { color: var(--success, #16a34a); }
.fb-toast.err { border-left-color: var(--danger); } .fb-toast.err .fb-ic { color: var(--danger); }
.fb-ic { flex: none; margin-top: 1px; color: var(--purple-600); }
.fb-text { flex: 1; min-width: 0; overflow-wrap: anywhere; }
.fb-act { flex: none; border: 0; background: transparent; color: var(--purple-600); font-weight: 700; font-size: 13px; padding: 0 4px; white-space: nowrap; }
.fb-act:hover { text-decoration: underline; }
.fb-x { flex: none; display: inline-grid; place-items: center; width: 24px; height: 24px; border: 0; border-radius: 6px; background: transparent; color: var(--muted); }
.fb-x:hover { background: var(--bg); }
.fb-enter-active, .fb-leave-active { transition: opacity .2s, transform .2s; }
.fb-enter-from, .fb-leave-to { opacity: 0; transform: translateY(8px); }
@media (prefers-reduced-motion: reduce) { .fb-bar::after, .spin { animation: none; } .fb-enter-active, .fb-leave-active { transition: none; } }
</style>
