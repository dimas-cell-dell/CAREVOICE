<script setup>
// Kartu ringkasan transkrip (Revisi B). Hanya bantu baca: bukan bagian SOAP dan tidak dikirim ke SIMRS.
// Isi ringkasan tidak pernah dicatat ke konsol atau log.
import { ref } from "vue";
import { Copy, Sparkles } from "lucide-vue-next";

const props = defineProps({
  text: { type: String, default: "" },
  status: { type: String, default: "nonaktif" },   // ok | kosong | gagal | nonaktif (cermin ai-backend)
});

// Pesan per status. Kunci harus sama dengan SummaryStatus di ai-backend (dicek tes kontrak).
const STATE = {
  ok: "",
  kosong: "Percakapan terlalu singkat untuk diringkas.",
  gagal: "Ringkasan tidak tersedia karena AI tidak dapat menyusun ringkasan yang setia pada transkrip.",
  nonaktif: "Ringkasan AI tidak aktif untuk sesi ini.",
};

const copied = ref(false);
const err = ref("");

async function copy() {
  err.value = "";
  try {
    await navigator.clipboard.writeText(props.text);
    copied.value = true;
    setTimeout(() => (copied.value = false), 1800);
  } catch {
    err.value = "Tidak bisa menyalin ke papan klip.";
  }
}
</script>

<template>
  <section class="card ts" aria-labelledby="ts-h">
    <header class="ts-h">
      <Sparkles :size="16" class="ts-ic" aria-hidden="true" />
      <h3 id="ts-h" class="h2">Ringkasan</h3>
      <span class="pill pill-warning nodot">Ringkasan AI, belum diverifikasi</span>
      <button v-if="status === 'ok' && text" class="btn btn-sm ts-copy" aria-label="Salin ringkasan" @click="copy">
        <Copy :size="14" />{{ copied ? "Tersalin" : "Salin" }}
      </button>
    </header>
    <p v-if="status === 'ok' && text" class="ts-txt">{{ text }}</p>
    <p v-else class="caption ts-empty" role="status">{{ STATE[status] || STATE.nonaktif }}</p>
    <p v-if="err" class="caption ts-err" role="alert">{{ err }}</p>
    <p class="caption">Bantu baca saja. Bukan bagian SOAP dan tidak dikirim ke SIMRS; periksa kembali dengan transkrip.</p>
  </section>
</template>

<style scoped>
.ts { padding: 16px 18px; margin-bottom: 16px; display: grid; gap: 8px; border-left: 3px solid var(--purple-600); }
.ts-h { display: flex; align-items: center; gap: 8px; flex-wrap: wrap; }
.ts-ic { color: var(--purple-600); }
.ts-copy { margin-left: auto; }
.ts-txt { font-size: 14px; line-height: 1.6; color: var(--ink); white-space: pre-line; }
.ts-empty { font-size: 13px; }
.ts-err { color: var(--danger); }
</style>
