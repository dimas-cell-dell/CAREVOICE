<script setup>
// Status Sistem (superadmin): keadaan layanan AI (STT, LLM, tabel terminologi) dan nilai bawaan server.
// Semua dari GET /platform/system; tidak ada data pasien di halaman ini.
import { onMounted, ref } from "vue";
import { Activity, RefreshCw, Server } from "lucide-vue-next";
import { api, errText } from "../../api.js";

const d = ref(null), err = ref(""), loading = ref(false), at = ref(null);

async function load() {
  loading.value = true; err.value = "";
  try { d.value = await api("/platform/system"); at.value = new Date(); } catch (e) { err.value = errText(e); } finally { loading.value = false; }
}
onMounted(load);

// Nilai status dari ai-backend bisa berupa teks, angka, boolean, daftar, atau objek kecil: tampilkan ringkas.
const show = (v) => (v === null || v === undefined || v === "" ? "—" : typeof v === "boolean" ? (v ? "ya" : "tidak") : Array.isArray(v) ? (v.length ? v.join(", ") : "—") : typeof v === "object" ? JSON.stringify(v) : String(v));
const pairs = (o) => Object.entries(o || {});
const clock = (t) => t.toLocaleTimeString("id-ID", { hour12: false }).replace(/\./g, ":");
</script>

<template>
  <div class="adm-wrap adm-wide">
    <p v-if="err" class="banner bad" role="alert">{{ err }}</p>

    <section class="card adm-box">
      <header class="adm-cardhead">
        <Activity :size="18" class="sys-ico" /><h2>Layanan AI</h2>
        <span v-if="d" class="adm-badge" :class="d.ai.reachable ? 'ok' : 'bad'">{{ d.ai.reachable ? "Terhubung" : "Tidak terjangkau" }}</span>
        <span v-if="at" class="adm-sub adm-spacer">diperiksa {{ clock(at) }}</span>
        <button class="btn adm-btn-sm" :class="{ 'adm-spacer': !at }" :disabled="loading" @click="load"><RefreshCw :size="14" />{{ loading ? "Memeriksa…" : "Periksa lagi" }}</button>
      </header>
      <div v-if="d" class="sys-body">
        <p v-if="!d.ai.reachable" class="banner"><span>Server tidak dapat menghubungi ai-backend di <b class="adm-mono">{{ d.ai_backend_url }}</b>. Rekaman tetap bisa diunggah, tetapi transkripsi dan penyusunan SOAP gagal sampai layanan ini hidup.</span></p>
        <dl class="adm-kv">
          <dt>Alamat ai-backend</dt><dd class="adm-mono">{{ d.ai_backend_url }}</dd>
        </dl>
        <div v-if="d.ai.reachable" class="sys-grid">
          <div><h3 class="sys-h">Transkripsi (STT)</h3>
            <dl class="adm-kv"><template v-for="[k, v] in pairs(d.ai.stt)" :key="k"><dt>{{ k }}</dt><dd>{{ show(v) }}</dd></template></dl>
            <p v-if="!pairs(d.ai.stt).length" class="adm-hint">Tidak ada keterangan.</p></div>
          <div><h3 class="sys-h">Model bahasa (LLM)</h3>
            <dl class="adm-kv"><template v-for="[k, v] in pairs(d.ai.llm)" :key="k"><dt>{{ k }}</dt><dd>{{ show(v) }}</dd></template></dl>
            <p v-if="!pairs(d.ai.llm).length" class="adm-hint">Tidak ada keterangan.</p></div>
        </div>
      </div>
    </section>

    <section v-if="d?.ai.reachable" class="card adm-box">
      <header class="adm-cardhead"><h2>Tabel terminologi</h2><span class="adm-count">{{ d.ai.terminology?.length ?? 0 }}</span></header>
      <div class="adm-scroll">
        <table class="adm-table adm-fig">
          <thead><tr><th>SISTEM</th><th style="width: 220px">VERSI</th><th style="width: 160px">JUMLAH KODE</th></tr></thead>
          <tbody>
            <tr v-for="t in d.ai.terminology || []" :key="t.code"><td class="adm-cell"><b>{{ t.code }}</b></td><td class="adm-cell">{{ t.version || "—" }}</td><td class="adm-cell">{{ Number(t.count).toLocaleString("id-ID") }}</td></tr>
            <tr v-if="!(d.ai.terminology || []).length"><td colspan="3" class="adm-empty">Belum ada tabel terminologi yang dimuat.</td></tr>
          </tbody>
        </table>
      </div>
    </section>

    <section v-if="d" class="card adm-box">
      <header class="adm-cardhead"><Server :size="18" class="sys-ico" /><h2>Nilai bawaan server</h2></header>
      <div class="sys-body">
        <dl class="adm-kv">
          <dt>Masa simpan transkrip &amp; data kunjungan</dt><dd>{{ d.default_retention_days }} hari <span class="adm-sub">(bisa diatur per rumah sakit)</span></dd>
          <dt>Masa sesi login</dt><dd>{{ d.default_session_minutes }} menit <span class="adm-sub">(bisa diatur per rumah sakit)</span></dd>
          <dt>Ukuran audio maksimal</dt><dd>{{ d.max_audio_mb }} MB</dd>
          <dt>Percobaan login per menit</dt><dd>{{ d.login_rate_per_min }} per alamat IP</dd>
          <dt>Simpan audio setelah transkripsi</dt><dd>{{ d.keep_audio ? "Ya (hanya untuk pengembangan)" : "Tidak, audio dihapus" }}</dd>
        </dl>
      </div>
    </section>
  </div>
</template>

<style scoped>
.sys-ico { color: var(--purple-600); flex: none; }
.sys-body { padding: 4px 20px 20px; display: grid; gap: 14px; }
.sys-grid { display: grid; grid-template-columns: 1fr 1fr; gap: 24px; }
.sys-h { font-size: 13px; font-weight: 700; margin-bottom: 8px; }
@media (max-width: 900px) { .sys-grid { grid-template-columns: 1fr; } }
</style>
