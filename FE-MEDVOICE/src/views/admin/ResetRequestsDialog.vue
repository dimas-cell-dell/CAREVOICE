<script setup>
// Dialog "Permintaan reset" (pola SIMRS): permintaan lupa kata sandi yang diajukan dari halaman login. Admin memverifikasi
// identitas pemohon di luar sistem, lalu menyetujui (kata sandi sementara tampil sekali) atau menolak dengan alasan.
import { onMounted, ref } from "vue";
import { Check, Copy, X } from "lucide-vue-next";
import { api, errText } from "../../api.js";
import { dateShort } from "../../format.js";
import Modal from "../../components/Modal.vue";

const props = defineProps({ platform: Boolean });
const emit = defineEmits(["close", "decided"]);
const opt = () => ({ platform: props.platform });

const items = ref(null), err = ref(""), busy = ref(null);
const rejecting = ref(null), note = ref(""), result = ref(null), copied = ref(false);

async function load() {
  try { items.value = (await api("/admin/users/password-reset-requests", opt())).items || []; err.value = ""; }
  catch (e) { items.value = []; err.value = errText(e); }
}
onMounted(load);

const login = (q) => q.email || q.nip || "@" + q.username;

async function approve(q) {
  busy.value = q.id; err.value = "";
  try {
    const r = await api(`/admin/users/password-reset-requests/${q.id}/approve`, { method: "POST", ...opt() });
    result.value = { who: q.display_name, login: q.email || q.nip || q.username, pw: r.temporary_password };
    await load(); emit("decided");
  } catch (e) { err.value = errText(e); await load(); } finally { busy.value = null; }
}
async function reject() {
  const q = rejecting.value; busy.value = q.id; err.value = "";
  try {
    await api(`/admin/users/password-reset-requests/${q.id}/reject`, { method: "POST", json: { note: note.value.trim() }, ...opt() });
    rejecting.value = null; note.value = ""; await load(); emit("decided");
  } catch (e) { err.value = errText(e); } finally { busy.value = null; }
}
async function copy(text) {
  try { await navigator.clipboard.writeText(text); copied.value = true; setTimeout(() => (copied.value = false), 1500); } catch { /* izin clipboard ditolak */ }
}
</script>

<template>
  <Modal :width="640" label="Permintaan reset kata sandi" @close="emit('close')">
    <h2 class="adm-modal-h">Permintaan reset kata sandi</h2>
    <p class="muted">Diajukan pengguna dari halaman login. Pastikan dulu pemohon memang pemilik akun (telepon atau tatap muka) sebelum menyetujui. Permintaan lebih dari 24 jam harus diajukan ulang.</p>

    <!-- Kata sandi sementara hasil persetujuan: tampil sekali -->
    <div v-if="result" class="rq-result" role="status">
      <p>Permintaan <b>{{ result.who }}</b> disetujui. Sampaikan kata sandi sementara ini lewat jalur aman; <b>hanya tampil sekali</b>.</p>
      <dl class="adm-kv">
        <dt>Login</dt><dd class="adm-mono">{{ result.login }}</dd>
        <dt>Kata sandi sementara</dt>
        <dd><div class="adm-secret"><span class="adm-mono">{{ result.pw }}</span>
          <button class="btn btn-sm" @click="copy(result.pw)"><component :is="copied ? Check : Copy" :size="14" />{{ copied ? "Tersalin" : "Salin" }}</button></div></dd>
      </dl>
      <button class="btn btn-sm" @click="result = null">Sudah saya catat</button>
    </div>

    <p v-if="err" class="banner bad" role="alert" style="margin-top: 12px"><span>{{ err }}</span></p>
    <p v-if="items === null" class="muted rq-empty">Memuat…</p>
    <p v-else-if="!items.length" class="muted rq-empty">Tidak ada permintaan yang menunggu.</p>
    <ul v-else class="rq-list">
      <li v-for="q in items" :key="q.id">
        <div class="rq-row">
          <div class="rq-who"><b>{{ q.display_name }}</b><small class="adm-mono">{{ login(q) }}</small><small>Diajukan {{ dateShort(q.requested_at) }}</small></div>
          <span v-if="q.expired" class="adm-badge warn" title="Lebih dari 24 jam: minta pemohon mengajukan ulang">Kedaluwarsa</span>
          <button class="btn btn-primary btn-sm" :disabled="q.expired || busy === q.id" @click="approve(q)"><Check :size="14" />Setujui</button>
          <button class="btn btn-sm" :disabled="busy === q.id" @click="rejecting = rejecting?.id === q.id ? null : q; note = ''"><X :size="14" />Tolak</button>
        </div>
        <form v-if="rejecting?.id === q.id" class="rq-reject" @submit.prevent="reject">
          <label :for="'rq-n-' + q.id">Alasan penolakan</label>
          <div class="rq-rrow"><input :id="'rq-n-' + q.id" v-model="note" class="input" required minlength="3" maxlength="200" placeholder="mis. identitas pemohon tidak dapat diverifikasi" autocomplete="off" />
            <button class="btn btn-danger btn-sm" :disabled="busy === q.id || note.trim().length < 3">Tolak permintaan</button></div>
        </form>
      </li>
    </ul>
    <div class="adm-modal-actions"><button class="btn" @click="emit('close')">Tutup</button></div>
  </Modal>
</template>

<style scoped>
.rq-empty { padding: 24px 0 8px; text-align: center; }
.rq-list { list-style: none; margin: 14px 0 0; padding: 0; border: 1px solid var(--border); border-radius: var(--radius-sm); }
.rq-list li { padding: 12px 14px; border-bottom: 1px solid var(--border); }
.rq-list li:last-child { border-bottom: 0; }
.rq-row { display: flex; align-items: center; gap: 8px; flex-wrap: wrap; }
.rq-who { display: grid; flex: 1; min-width: 180px; }
.rq-who small { color: var(--muted); font-size: 12px; }
.rq-reject { display: grid; gap: 6px; margin-top: 10px; }
.rq-reject label { font-size: 13px; font-weight: 600; }
.rq-rrow { display: flex; gap: 8px; }
.rq-rrow .input { height: 36px; }
.rq-result { display: grid; gap: 10px; margin-top: 14px; padding: 14px; border-radius: var(--radius-sm); background: var(--success-bg); }
.rq-result p { margin: 0; }
</style>
