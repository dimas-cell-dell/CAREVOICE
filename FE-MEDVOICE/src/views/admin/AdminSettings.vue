<script setup>
// Pengaturan rumah sakit, dua tab: Data & Privasi (termasuk format dokumentasi) | Log audit.
// Status layanan STT/LLM, terminologi, dan daftar peran ada di halaman Sistem (khusus superadmin).
import { computed, onMounted, ref } from "vue";
import { Trash2 } from "lucide-vue-next";
import { api, can, errText } from "../../api.js";
import { noticeRef } from "../../net.js";
import Modal from "../../components/Modal.vue";
import AuditLog from "./AuditLog.vue";

const TABS = [["privasi", "Data & Privasi"], ...(can("audit:read") ? [["audit", "Log audit"]] : [])];
const RETENTION = [7, 14, 30, 60, 90, 180, 365];
const SESSION = [[30, "30 menit"], [60, "1 jam"], [120, "2 jam"], [240, "4 jam"], [480, "8 jam"], [720, "12 jam"], [1440, "24 jam"]];
const DEFAULT_CONSENT = "Percakapan akan direkam dan diubah menjadi teks untuk membantu dokter menyusun rekam medis. Audio dihapus sesuai kebijakan retensi rumah sakit, dan hasil AI selalu ditinjau dokter.";

const tab = ref("privasi");
const d = ref(null), err = ref(""), notice = noticeRef(), busy = ref(""), confirmPurge = ref(false);
const retention = ref(""), consent = ref(""), session = ref(""), anchor = ref("");

function fill(x) { d.value = x; retention.value = x.privacy.retention_custom ?? ""; consent.value = x.privacy.consent_text || ""; session.value = x.security.session_custom ?? ""; anchor.value = x.clinical?.period_anchor_custom || ""; }
async function load() { err.value = ""; try { fill(await api("/admin/settings")); } catch (e) { err.value = errText(e); } }
onMounted(load);

async function save(name, path, json, ok) {
  err.value = ""; notice.value = ""; busy.value = name;
  try { const r = await api(path, { method: "PUT", json }); notice.value = typeof ok === "function" ? ok(r) : ok; await load(); }
  catch (e) { err.value = errText(e); } finally { busy.value = ""; }
}
const saveRetention = () => save("ret", "/admin/settings/privacy", { retention_days: retention.value === "" ? null : Number(retention.value) },
  (r) => `Masa simpan disimpan; ${r.transcripts_recalculated ?? 0} transkrip yang sudah tersimpan ikut dihitung ulang.`);
const saveConsent = () => save("con", "/admin/settings/privacy", { consent_text: consent.value.trim() || null }, "Teks persetujuan disimpan. Dokter melihatnya pada sesi berikutnya.");
const resetConsent = () => { consent.value = ""; return saveConsent(); };
const saveSession = () => save("ses", "/admin/settings/security", { session_minutes: session.value === "" ? null : Number(session.value) }, "Masa sesi disimpan. Berlaku pada login berikutnya.");
// Jangkar periode Subjektif: membentuk judul "Hari {jangkar}" dan "3 Hari Sebelum {jangkar}". Server memvalidasi ulang.
const ANCHOR_RE = /^[A-Za-z][A-Za-z ]*$/;
const anchorClean = computed(() => anchor.value.trim().replace(/\s+/g, " "));
const anchorErr = computed(() => (anchorClean.value && (anchorClean.value.length < 3 || anchorClean.value.length > 60 || !ANCHOR_RE.test(anchorClean.value)) ? "Hanya huruf dan spasi, 3-60 karakter, diawali huruf." : ""));
const anchorPreview = computed(() => anchorClean.value || d.value?.clinical?.period_anchor_default || "");
const ancDirty = computed(() => (anchorClean.value || null) !== (d.value?.clinical?.period_anchor_custom || null));
const saveAnchor = () => save("anc", "/admin/settings/clinical", anchorClean.value ? { period_anchor: anchorClean.value } : { reset_period_anchor: true }, "Label periode disimpan. Berlaku untuk analisis berikutnya.");
const resetAnchor = () => { anchor.value = ""; return saveAnchor(); };
async function purge() {
  confirmPurge.value = false; busy.value = "purge"; notice.value = ""; err.value = "";
  try { const r = await api("/admin/settings/purge", { method: "POST" }); notice.value = `${r.transcripts_purged} transkrip kedaluwarsa dihapus.`; await load(); }
  catch (e) { err.value = errText(e); } finally { busy.value = ""; }
}
const n = (x) => new Intl.NumberFormat("id-ID").format(x);
const label = (m) => (m % 60 === 0 ? `${m / 60} jam` : `${m} menit`);
const retDirty = computed(() => (retention.value === "" ? null : Number(retention.value)) !== (d.value?.privacy.retention_custom ?? null));
const conDirty = computed(() => (consent.value.trim() || null) !== (d.value?.privacy.consent_text || null));
const sesDirty = computed(() => (session.value === "" ? null : Number(session.value)) !== (d.value?.security.session_custom ?? null));
</script>

<template>
  <div v-if="d" class="adm-wrap adm-wide">
    <div class="adm-tabs" role="tablist">
      <button v-for="t in TABS" :key="t[0]" class="adm-tab" :class="{ on: tab === t[0] }" role="tab" :aria-selected="tab === t[0]" @click="tab = t[0]">{{ t[1] }}</button>
    </div>
    <p v-if="err" class="banner bad" role="alert">{{ err }}</p>
    <p v-if="d.keep_audio" class="banner bad" role="alert"><b>Mode uji aktif di server:</b> audio rekaman TIDAK dihapus setelah diproses. Hubungi pengelola server; jangan dipakai dengan data pasien nyata.</p>

    <template v-if="tab === 'privasi'">
      <section class="card adm-card">
        <div class="adm-head"><div><h2 class="h2">Retensi transkrip</h2><p>Berapa lama teks transkrip disimpan sebelum dihapus otomatis. Berlaku juga untuk transkrip yang sudah tersimpan.</p></div></div>
        <div class="adm-row">
          <select v-model="retention" class="input" style="max-width: 280px" aria-label="Masa simpan transkrip">
            <option value="">Bawaan server ({{ d.privacy.retention_default }} hari)</option>
            <option v-for="r in RETENTION" :key="r" :value="r">{{ r }} hari</option>
          </select>
          <button class="btn btn-primary" :disabled="!retDirty || busy === 'ret'" @click="saveRetention">{{ busy === "ret" ? "Menyimpan…" : "Simpan" }}</button>
          <span class="adm-hint">Berlaku sekarang: <b>{{ d.privacy.retention_days }} hari</b> · {{ n(d.transcripts.stored) }} transkrip tersimpan</span>
          <button v-if="d.transcripts.due_for_purge" class="btn adm-btn-sm adm-spacer" :disabled="busy === 'purge'" @click="confirmPurge = true"><Trash2 :size="13" />Hapus {{ n(d.transcripts.due_for_purge) }} yang kedaluwarsa</button>
        </div>
      </section>

      <section class="card adm-card">
        <div class="adm-head"><div><h2 class="h2">Teks persetujuan pasien</h2><p>Ditampilkan dokter sebelum merekam. Kosongkan untuk memakai teks bawaan aplikasi. Sebaiknya ditinjau pihak hukum/komite etik rumah sakit.</p></div></div>
        <textarea v-model="consent" class="adm-textarea" style="font-family: inherit; font-size: 14px; min-height: 100px" maxlength="2000" :placeholder="DEFAULT_CONSENT" aria-label="Teks persetujuan" />
        <div class="adm-row">
          <button class="btn btn-primary" :disabled="!conDirty || busy === 'con'" @click="saveConsent">Simpan teks</button>
          <button class="btn" :disabled="!d.privacy.consent_text || busy === 'con'" @click="resetConsent">Kembalikan ke teks bawaan</button>
          <span class="adm-hint adm-spacer">{{ consent.length }} / 2000</span>
        </div>
      </section>

      <section class="card adm-card">
        <div class="adm-head"><div><h2 class="h2">Masa sesi login</h2><p>Berapa lama pengguna tetap masuk sebelum diminta login ulang. Berlaku pada login berikutnya.</p></div></div>
        <div class="adm-row">
          <select v-model="session" class="input" style="max-width: 280px" aria-label="Masa sesi login">
            <option value="">Bawaan server ({{ label(d.security.session_default) }})</option>
            <option v-for="s in SESSION" :key="s[0]" :value="s[0]">{{ s[1] }}</option>
          </select>
          <button class="btn btn-primary" :disabled="!sesDirty || busy === 'ses'" @click="saveSession">{{ busy === "ses" ? "Menyimpan…" : "Simpan" }}</button>
          <span class="adm-hint">Berlaku sekarang: <b>{{ label(d.security.session_minutes) }}</b></span>
        </div>
      </section>

      <section v-if="d.clinical" class="card adm-card">
        <div class="adm-head"><div><h2 class="h2">Label periode Subjektif</h2><p>Jangkar judul periode pada bagian Subjektif SOAP. Kosongkan untuk memakai bawaan. Berlaku untuk analisis berikutnya; SOAP yang sudah ada tidak berubah.</p></div></div>
        <div class="adm-row">
          <input v-model="anchor" class="input" style="max-width: 320px" maxlength="60" :placeholder="d.clinical.period_anchor_default" aria-label="Label periode Subjektif" :aria-invalid="!!anchorErr" />
          <button class="btn btn-primary" :disabled="!ancDirty || !!anchorErr || busy === 'anc'" @click="saveAnchor">{{ busy === "anc" ? "Menyimpan…" : "Simpan" }}</button>
          <button class="btn" :disabled="!d.clinical.period_anchor_custom || busy === 'anc'" @click="resetAnchor">Kembalikan ke bawaan</button>
        </div>
        <p v-if="anchorErr" class="adm-hint" style="color: var(--danger)" role="alert">{{ anchorErr }}</p>
        <p v-else class="adm-hint">Contoh judul: <b>Hari {{ anchorPreview }}</b> · <b>3 Hari Sebelum {{ anchorPreview }}</b> · Berlaku sekarang: <b>{{ d.clinical.period_anchor }}</b></p>
      </section>

      <p class="adm-hint">Dikunci sistem dan tidak bisa dimatikan: audio dihapus segera setelah menjadi teks, consent wajib sebelum merekam, dan hasil AI wajib disetujui dokter sebelum dikirim.</p>
    </template>

    <AuditLog v-else />

    <Modal v-if="confirmPurge" :width="460" label="Bersihkan transkrip" @close="confirmPurge = false">
      <h2 class="adm-modal-h">Hapus {{ n(d.transcripts.due_for_purge) }} transkrip kedaluwarsa?</h2>
      <p class="muted">Isi teks transkrip yang sudah lewat masa simpan dihapus permanen. SOAP yang sudah disetujui dan riwayat sesi tidak ikut terhapus. Ini sama dengan pembersihan terjadwal, hanya dijalankan sekarang untuk RS Anda.</p>
      <div class="adm-modal-actions"><button class="btn" @click="confirmPurge = false">Batal</button><button class="btn btn-danger" @click="purge">Ya, hapus</button></div>
    </Modal>
  </div>
  <p v-else-if="err" class="banner bad" role="alert">{{ err }}</p>
</template>
