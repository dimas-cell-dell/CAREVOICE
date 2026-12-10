<script setup>
// Rumah Sakit (izin hospital:manage): daftar rumah sakit di platform, tambah rumah sakit beserta admin pertamanya, atur
// batas pemakaian, aktif/nonaktif, dan berpindah bekerja ke rumah sakit lain. Di bawahnya: akun platform (superadmin).
// Semua panggilan di sini milik platform, jadi dikirim tanpa konteks rumah sakit.
import { onMounted, onUnmounted, ref } from "vue";
import { MoreHorizontal, Plus } from "lucide-vue-next";
import { api, auth, errText, setHospital } from "../../api.js";
import { noticeRef } from "../../net.js";
import { app } from "../../store.js";
import { dateShort } from "../../format.js";
import Modal from "../../components/Modal.vue";
import SecretModal from "../../components/SecretModal.vue";
import AdminUsers from "./AdminUsers.vue";

const P = { platform: true };
const hospitals = ref(null), err = ref(""), notice = noticeRef(), busy = ref(false), formErr = ref("");
const menu = ref(null), form = ref(null), limits = ref(null), confirm = ref(null), secret = ref(null);

async function load() {
  try { hospitals.value = (await api("/platform/hospitals", P)).items; err.value = ""; } catch (e) { err.value = errText(e); }
}
const closeMenu = () => { menu.value = null; };
onMounted(() => { load(); document.addEventListener("click", closeMenu); window.addEventListener("scroll", closeMenu, true); window.addEventListener("resize", closeMenu); });
onUnmounted(() => { document.removeEventListener("click", closeMenu); window.removeEventListener("scroll", closeMenu, true); window.removeEventListener("resize", closeMenu); });

const quota = (h) => (h.monthly_quota ? `${h.sessions_this_month} dari ${h.monthly_quota}` : `${h.sessions_this_month}`);
function openMenu(h, e) {
  if (menu.value?.h.id === h.id) { menu.value = null; return; }
  const r = e.currentTarget.getBoundingClientRect(), w = 220, hgt = 150;
  menu.value = { h, left: Math.max(8, Math.min(r.right - w, window.innerWidth - w - 8)), top: r.bottom + hgt > window.innerHeight - 8 ? Math.max(8, r.top - hgt - 4) : r.bottom + 4 };
}
// Daftar rumah sakit di sidebar ikut diperbarui.
const changed = () => { app.hospitalsRev = (app.hospitalsRev || 0) + 1; };

async function workIn(h) {
  menu.value = null; err.value = "";
  try { await setHospital(h.id); notice.value = `Sekarang bekerja di ${h.name}.`; changed(); } catch (e) { err.value = errText(e); }
}

function openNew() { formErr.value = ""; form.value = { name: "", rate: 60, quota: "", display_name: "", email: "", nip: "", password: "" }; }
async function create() {
  const f = form.value; formErr.value = ""; busy.value = true;
  try {
    const r = await api("/platform/hospitals", { method: "POST", ...P, json: {
      name: f.name.trim(), rate_limit_per_min: Number(f.rate) || 60, monthly_quota: f.quota === "" ? null : Number(f.quota),
      admin: { display_name: f.display_name, email: f.email.trim() || null, nip: f.nip.trim() || null, password: f.password || null } } });
    form.value = null; notice.value = `Rumah sakit ${r.name} dibuat.`;
    if (r.admin.temporary_password) secret.value = { title: "Rumah sakit dibuat", who: f.display_name + " (admin " + r.name + ")", login: f.email.trim() || f.nip.trim(), pw: r.admin.temporary_password };
    await load(); changed();
    if (!auth.hospital) await setHospital(r.id);              // rumah sakit pertama: langsung jadi tempat bekerja
  } catch (e) { formErr.value = errText(e); } finally { busy.value = false; }
}
function openLimits(h) { menu.value = null; formErr.value = ""; limits.value = { h, rate: h.rate_limit_per_min, quota: h.monthly_quota ?? "" }; }
async function saveLimits() {
  const l = limits.value; formErr.value = ""; busy.value = true;
  try {
    await api("/platform/hospitals/" + l.h.id, { method: "PUT", ...P, json: { rate_limit_per_min: Number(l.rate), monthly_quota: l.quota === "" ? null : Number(l.quota) } });
    limits.value = null; notice.value = `Batas ${l.h.name} disimpan.`; await load();
  } catch (e) { formErr.value = errText(e); } finally { busy.value = false; }
}
async function toggle() {
  const h = confirm.value; busy.value = true; formErr.value = "";
  try {
    await api("/platform/hospitals/" + h.id, { method: "PUT", ...P, json: { active: !h.active } });
    notice.value = h.active ? `${h.name} dinonaktifkan; semua penggunanya tidak bisa login.` : `${h.name} diaktifkan kembali.`;
    confirm.value = null; await load(); changed();
  } catch (e) { formErr.value = errText(e); } finally { busy.value = false; }
}
</script>

<template>
  <div class="hs">
    <p v-if="err" class="banner bad" role="alert"><span>{{ err }}</span></p>

    <section class="card hs-card">
      <div class="hs-toolbar"><h2>Rumah sakit <span class="adm-count">{{ hospitals?.length ?? 0 }}</span></h2>
        <button class="btn btn-primary" @click="openNew"><Plus :size="15" />Tambah rumah sakit</button></div>
      <div class="adm-scroll">
        <table class="hs-table">
          <thead><tr><th>Rumah sakit</th><th>Adapter SIMRS</th><th>Pengguna aktif</th><th>Sesi bulan ini</th><th>Batas API</th><th>Status</th><th class="hs-thact">Aksi</th></tr></thead>
          <tbody>
            <tr v-for="h in hospitals || []" :key="h.id" :class="{ cur: h.id === auth.hospital }">
              <td><div class="hs-name adm-mono">{{ h.name }}<span v-if="h.id === auth.hospital" class="hs-here">sedang dikerjakan</span></div><div class="hs-sub">Dibuat {{ dateShort(h.created_at) }}</div></td>
              <td>{{ h.adapter }}</td>
              <td>{{ h.active_users }} <span class="hs-sub">({{ h.active_admins }} pengelola)</span><span v-if="!h.active_admins" class="hs-b bad">Tanpa pengelola</span></td>
              <td>{{ quota(h) }}<span v-if="!h.monthly_quota" class="hs-sub"> (tanpa kuota)</span></td>
              <td>{{ h.rate_limit_per_min }} / menit</td>
              <td><span class="hs-b" :class="h.active ? '' : 'bad'">{{ h.active ? "Aktif" : "Nonaktif" }}</span></td>
              <td class="hs-act" @click.stop><button class="adm-ib" :aria-label="'Aksi untuk ' + h.name" aria-haspopup="menu" @click.stop="openMenu(h, $event)"><MoreHorizontal :size="18" /></button></td>
            </tr>
            <tr v-if="hospitals && !hospitals.length"><td colspan="7" class="adm-empty">Belum ada rumah sakit. Tambahkan rumah sakit pertama untuk mulai.</td></tr>
            <tr v-if="!hospitals"><td colspan="7" class="adm-empty">Memuat…</td></tr>
          </tbody>
        </table>
      </div>
      <p class="adm-hint">Rumah sakit tempat Anda bekerja dipilih di sidebar. Semua menu (pengguna, role, antrean, integrasi, pengaturan) berlaku untuk rumah sakit itu, dan setiap tindakan Anda tercatat di log audit rumah sakit tersebut.</p>
    </section>

    <!-- Akun platform (superadmin): dikelola tanpa konteks rumah sakit -->
    <AdminUsers platform title="Akun platform (superadmin)" />

    <Teleport to="body">
      <div v-if="menu" class="adm-menu card" role="menu" :style="{ top: menu.top + 'px', left: menu.left + 'px' }" @click.stop>
        <button role="menuitem" :disabled="menu.h.id === auth.hospital" @click="workIn(menu.h)">Bekerja di rumah sakit ini</button>
        <button role="menuitem" @click="openLimits(menu.h)">Atur batas</button>
        <hr class="hs-sep" />
        <button role="menuitem" :class="{ 'adm-danger': menu.h.active }" @click="confirm = menu.h; menu = null; formErr = ''">{{ menu.h.active ? "Nonaktifkan" : "Aktifkan" }}</button>
      </div>
    </Teleport>

    <Modal v-if="form" :width="620" label="Tambah rumah sakit" @close="form = null">
      <form @submit.prevent="create">
        <h2 class="adm-modal-h">Tambah rumah sakit</h2>
        <p class="muted">Setiap rumah sakit dibuat bersama satu akun admin, yang kemudian mengelola pengguna dan role-nya sendiri.</p>
        <div class="adm-form" style="margin-top: 14px">
          <div class="field adm-full"><label for="h-n">Kode rumah sakit</label><input id="h-n" v-model="form.name" class="input adm-mono" required placeholder="rs-harapan-bandung" autocomplete="off" />
            <span class="adm-hint">Huruf kecil, angka, dan tanda strip; 3-60 karakter. Tidak bisa diubah setelah dibuat.</span></div>
          <div class="field"><label for="h-r">Batas permintaan API per menit</label><input id="h-r" v-model="form.rate" class="input" type="number" min="1" max="10000" required /></div>
          <div class="field"><label for="h-q">Kuota sesi per bulan</label><input id="h-q" v-model="form.quota" class="input" type="number" min="1" placeholder="Kosong = tanpa kuota" /></div>
          <div class="adm-full" style="font-weight: 700; margin-top: 4px">Admin pertama</div>
          <div class="field adm-full"><label for="h-an">Nama lengkap</label><input id="h-an" v-model="form.display_name" class="input" required maxlength="200" /></div>
          <div class="field"><label for="h-ae">Email</label><input id="h-ae" v-model="form.email" class="input" type="email" autocomplete="off" placeholder="admin@rs.co.id" /></div>
          <div class="field"><label for="h-ai">NIP</label><input id="h-ai" v-model="form.nip" class="input" autocomplete="off" /></div>
          <div class="field adm-full"><label for="h-ap">Kata sandi awal</label><input id="h-ap" v-model="form.password" class="input" type="text" autocomplete="off" placeholder="Kosong = dibuat otomatis dan ditampilkan sekali" />
            <span class="adm-hint">Admin wajib mengganti kata sandi ini saat pertama kali masuk.</span></div>
        </div>
        <p v-if="formErr" class="banner bad" role="alert" style="margin-top: 14px"><span>{{ formErr }}</span></p>
        <div class="adm-modal-actions"><button type="button" class="btn" @click="form = null">Batal</button><button class="btn btn-primary" :disabled="busy">{{ busy ? "Menyimpan…" : "Tambah rumah sakit" }}</button></div>
      </form>
    </Modal>

    <Modal v-if="limits" :width="480" label="Atur batas pemakaian" @close="limits = null">
      <form @submit.prevent="saveLimits">
        <h2 class="adm-modal-h">Atur batas</h2>
        <p class="muted">Batas untuk <span class="adm-mono">{{ limits.h.name }}</span>. Batas permintaan berlaku untuk integrasi lewat kunci API, bukan untuk pemakaian lewat layar.</p>
        <div class="adm-form" style="margin-top: 14px">
          <div class="field"><label for="l-r">Permintaan API per menit</label><input id="l-r" v-model="limits.rate" class="input" type="number" min="1" max="10000" required /></div>
          <div class="field"><label for="l-q">Kuota sesi per bulan</label><input id="l-q" v-model="limits.quota" class="input" type="number" min="1" placeholder="Kosong = tanpa kuota" /></div>
        </div>
        <p class="adm-hint" style="margin-top: 10px">Sesi bulan ini: {{ limits.h.sessions_this_month }}.</p>
        <p v-if="formErr" class="banner bad" role="alert" style="margin-top: 12px"><span>{{ formErr }}</span></p>
        <div class="adm-modal-actions"><button type="button" class="btn" @click="limits = null">Batal</button><button class="btn btn-primary" :disabled="busy">{{ busy ? "Menyimpan…" : "Simpan" }}</button></div>
      </form>
    </Modal>

    <Modal v-if="confirm" :width="460" label="Konfirmasi" @close="confirm = null">
      <h2 class="adm-modal-h">{{ confirm.active ? "Nonaktifkan" : "Aktifkan" }} {{ confirm.name }}?</h2>
      <p class="muted"><template v-if="confirm.active">Semua pengguna ({{ confirm.active_users }}) langsung tidak bisa login dan kunci API rumah sakit ini ditolak. Data dan riwayat tetap tersimpan, dan bisa diaktifkan kembali kapan saja.</template>
        <template v-else>Pengguna dan kunci API rumah sakit ini bisa dipakai lagi.</template></p>
      <p v-if="formErr" class="banner bad" role="alert" style="margin-top: 12px"><span>{{ formErr }}</span></p>
      <div class="adm-modal-actions"><button class="btn" @click="confirm = null">Batal</button>
        <button class="btn" :class="confirm.active ? 'btn-danger' : 'btn-primary'" :disabled="busy" @click="toggle">{{ busy ? "Memproses…" : "Ya, lanjutkan" }}</button></div>
    </Modal>

    <SecretModal v-if="secret" v-bind="secret" @close="secret = null" />
  </div>
</template>

<style scoped>
.hs { display: grid; gap: 16px; }
.hs-card { padding: 16px; display: grid; gap: 14px; }
.hs-toolbar { display: flex; align-items: center; justify-content: space-between; gap: 10px; flex-wrap: wrap; }
.hs-toolbar h2 { font-size: 16px; font-weight: 700; margin: 0; display: flex; align-items: center; gap: 8px; }
.hs-toolbar .btn { height: 36px; font-size: 13px; }
.hs-table { width: 100%; border-collapse: collapse; min-width: 860px; }
.hs-table th { text-align: left; font-size: 13px; font-weight: 600; color: var(--muted); padding: 10px 12px; border-bottom: 1px solid var(--border); white-space: nowrap; }
.hs-table td { padding: 10px 12px; border-bottom: 1px solid var(--border); vertical-align: middle; font-size: 14px; }
.hs-table tbody tr:hover td { background: var(--bg); }
.hs-table tr.cur td { background: var(--purple-50); }
.hs-thact { width: 56px; }
.hs-name { font-weight: 600; display: flex; align-items: center; gap: 8px; flex-wrap: wrap; }
.hs-here { font-family: inherit; padding: 1px 8px; border-radius: 999px; background: var(--purple-100); color: var(--purple-700); font-size: 11px; font-weight: 700; }
.hs-sub { color: var(--muted); font-size: 12px; }
.hs-b { display: inline-flex; padding: 2px 10px; border-radius: 999px; font-size: 12px; font-weight: 600; background: var(--bg); color: var(--muted); white-space: nowrap; margin-left: 6px; }
td > .hs-b:first-child { margin-left: 0; }
.hs-b.bad { background: var(--danger-bg); color: var(--danger); }
.hs-act { text-align: right; }
.hs-sep { border: 0; border-top: 1px solid var(--border); margin: 4px 0; }
</style>
