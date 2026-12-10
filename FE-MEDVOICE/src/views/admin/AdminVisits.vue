<script setup>
// Antrean & Unit (admin RS): daftar kunjungan per tanggal dan unit/poli rumah sakit. Semua data dari database
// (GET/POST/PUT /admin/visits dan /admin/units); antrean yang dilihat dokter berasal dari data yang sama.
// SIMRS juga bisa mengisinya lewat kunci API (POST /visits/sync).
import { computed, onMounted, ref, watch } from "vue";
import { Ban, CalendarDays, Pencil, Plus, Power, RotateCcw, Stethoscope } from "lucide-vue-next";
import { api, errText } from "../../api.js";
import { noticeRef } from "../../net.js";
import Modal from "../../components/Modal.vue";

const localDate = (d = new Date()) => `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, "0")}-${String(d.getDate()).padStart(2, "0")}`;
const STATE = { menunggu: ["Menunggu", "ok"], belum_hadir: ["Belum hadir", "warn"], batal: ["Batal", ""] };

const date = ref(localDate()), unitFilter = ref(""), doctorFilter = ref("");
const visits = ref(null), units = ref([]), doctors = ref([]);
const err = ref(""), notice = noticeRef(), loading = ref(false), busy = ref(false), formErr = ref("");
const form = ref(null), unitForm = ref(null);

const activeUnits = computed(() => units.value.filter((u) => u.active));
const items = computed(() => visits.value?.items || []);
const counts = computed(() => ({ total: items.value.length, waiting: items.value.filter((v) => v.state !== "batal").length }));

let seq = 0;
async function loadVisits() {
  const my = ++seq;                                          // respons lama (tanggal/saringan sudah berganti) tidak boleh menimpa yang baru
  loading.value = true;
  const p = new URLSearchParams({ date: date.value });
  if (unitFilter.value) p.set("unit_id", unitFilter.value);
  if (doctorFilter.value) p.set("doctor_id", doctorFilter.value);
  try { const r = await api("/admin/visits?" + p); if (my === seq) { visits.value = r; err.value = ""; } }
  catch (e) { if (my === seq) err.value = errText(e); } finally { if (my === seq) loading.value = false; }
}
async function loadUnits() { try { units.value = (await api("/admin/units")).items; } catch (e) { err.value = errText(e); } }
async function loadDoctors() {
  try { doctors.value = (await api("/admin/visits/doctors")).items; } catch (e) { err.value = errText(e); }
}
onMounted(() => { loadUnits(); loadDoctors(); loadVisits(); });
watch([date, unitFilter, doctorFilter], loadVisits);

function openNew() {
  formErr.value = "";
  form.value = { id: null, no_rawat: "", unit_id: activeUnits.value[0]?.id || "", doctor_id: doctorFilter.value || doctors.value[0]?.id || "", visit_date: date.value,
    visit_time: "", patient_name: "", patient_rm: "", sex: "L", birth_date: "", complaint: "", state: "menunggu" };
}
function openEdit(v) {
  formErr.value = "";
  form.value = { id: v.id, no_rawat: v.no_rawat, unit_id: v.unit_id, doctor_id: v.doctor_id, visit_date: v.visit_date, visit_time: v.visit_time || "",
    patient_name: v.patient_name, patient_rm: v.patient_rm, sex: v.sex, birth_date: v.birth_date, complaint: v.complaint || "", state: v.state };
}
async function save() {
  const f = form.value; formErr.value = ""; busy.value = true;
  const body = { unit_id: f.unit_id, doctor_id: f.doctor_id, visit_date: f.visit_date, visit_time: f.visit_time, patient_name: f.patient_name,
    patient_rm: f.patient_rm, sex: f.sex, birth_date: f.birth_date, complaint: f.complaint, state: f.state };
  try {
    if (f.id) await api("/admin/visits/" + f.id, { method: "PUT", json: body });
    else await api("/admin/visits", { method: "POST", json: { ...body, no_rawat: f.no_rawat } });
    form.value = null; notice.value = f.id ? "Kunjungan diperbarui." : `${f.patient_name} masuk antrean.`;
    await loadVisits();
  } catch (e) { formErr.value = errText(e); } finally { busy.value = false; }
}
async function setState(v, state) {
  err.value = "";
  try {
    await api("/admin/visits/" + v.id, { method: "PUT", json: { state } });
    notice.value = state === "batal" ? `Kunjungan ${v.patient_name} dibatalkan; keluar dari antrean dokter.` : `Kunjungan ${v.patient_name} dikembalikan ke antrean.`;
    await loadVisits();
  } catch (e) { err.value = errText(e); }
}

function openUnit(u) { formErr.value = ""; unitForm.value = u ? { id: u.id, name: u.name } : { id: null, name: "" }; }
async function saveUnit() {
  const f = unitForm.value; formErr.value = ""; busy.value = true;
  try {
    if (f.id) await api("/admin/units/" + f.id, { method: "PUT", json: { name: f.name } });
    else await api("/admin/units", { method: "POST", json: { name: f.name } });
    unitForm.value = null; notice.value = "Unit disimpan."; await loadUnits(); await loadVisits();
  } catch (e) { formErr.value = errText(e); } finally { busy.value = false; }
}
async function toggleUnit(u) {
  err.value = "";
  try { await api("/admin/units/" + u.id, { method: "PUT", json: { active: !u.active } }); notice.value = u.active ? `${u.name} dinonaktifkan; tidak bisa dipilih untuk kunjungan baru.` : `${u.name} diaktifkan kembali.`; await loadUnits(); }
  catch (e) { err.value = errText(e); }
}
</script>

<template>
  <div class="adm-split">
    <div class="adm-main">
      <p v-if="err" class="banner bad" role="alert" style="margin-bottom: 12px">{{ err }}</p>

      <section class="card adm-box">
        <header class="adm-cardhead vis-head">
          <CalendarDays :size="18" class="vis-ico" /><h2>Antrean kunjungan</h2><span class="adm-count">{{ counts.waiting }}</span>
          <input v-model="date" type="date" class="input vis-in" aria-label="Tanggal kunjungan" />
          <select v-model="unitFilter" class="input vis-in" aria-label="Saring unit"><option value="">Semua unit</option><option v-for="u in units" :key="u.id" :value="u.id">{{ u.name }}</option></select>
          <select v-model="doctorFilter" class="input vis-in" aria-label="Saring dokter"><option value="">Semua dokter</option><option v-for="d in doctors" :key="d.id" :value="d.id">{{ d.display_name }}</option></select>
          <button class="btn btn-primary adm-btn-sm adm-spacer" :disabled="!activeUnits.length || !doctors.length" @click="openNew"><Plus :size="15" />Daftarkan pasien</button>
        </header>
        <p v-if="!activeUnits.length" class="adm-hint vis-pad">Belum ada unit aktif. Tambahkan unit di panel kanan sebelum mendaftarkan pasien.</p>
        <div class="adm-scroll">
          <table class="adm-table adm-fig">
            <thead><tr><th style="width: 70px">JAM</th><th>PASIEN</th><th style="width: 170px">NO. RAWAT</th><th style="width: 150px">UNIT</th><th style="width: 170px">DOKTER</th><th style="width: 120px">STATUS</th><th style="width: 90px" /></tr></thead>
            <tbody>
              <tr v-for="v in items" :key="v.id" :class="{ 'adm-off': v.state === 'batal' }">
                <td class="adm-cell">{{ v.visit_time || "—" }}</td>
                <td><div class="adm-name">{{ v.patient_name }}</div><div class="adm-sub">RM {{ v.patient_rm }} · {{ v.sex }} · {{ v.age }} th<template v-if="v.complaint"> · {{ v.complaint }}</template></div></td>
                <td class="adm-cell adm-mono">{{ v.no_rawat }}</td>
                <td class="adm-cell">{{ v.unit }}</td>
                <td class="adm-cell">{{ v.doctor }}</td>
                <td><span class="adm-badge" :class="STATE[v.state]?.[1]">{{ STATE[v.state]?.[0] || v.state }}</span></td>
                <td class="adm-act vis-act">
                  <button class="adm-ib" :aria-label="'Ubah kunjungan ' + v.patient_name" title="Ubah" @click="openEdit(v)"><Pencil :size="16" /></button>
                  <button v-if="v.state !== 'batal'" class="adm-ib" :aria-label="'Batalkan kunjungan ' + v.patient_name" title="Batalkan" @click="setState(v, 'batal')"><Ban :size="16" /></button>
                  <button v-else class="adm-ib" :aria-label="'Kembalikan kunjungan ' + v.patient_name" title="Kembalikan ke antrean" @click="setState(v, 'menunggu')"><RotateCcw :size="16" /></button>
                </td>
              </tr>
              <tr v-if="visits && !items.length"><td colspan="7" class="adm-empty">{{ loading ? "Memuat…" : "Belum ada kunjungan pada tanggal ini." }}</td></tr>
            </tbody>
          </table>
        </div>
      </section>
      <p class="adm-hint" style="margin-top: 12px">Dokter melihat kunjungannya sendiri pada hari itu di halaman Antrean Pasien. SIMRS rumah sakit juga bisa mengirim antrean otomatis lewat kunci API (lihat Integrasi SIMRS).</p>
    </div>

    <aside class="adm-side">
      <section class="card adm-box" aria-label="Unit">
        <div class="adm-sidehead"><Stethoscope :size="18" class="adm-ico" /><h2>Unit / Poli</h2><span class="adm-count">{{ activeUnits.length }}</span>
          <button class="btn btn-primary adm-btn-sm adm-spacer" @click="openUnit(null)"><Plus :size="15" />Tambah</button></div>
        <ul class="vis-units">
          <li v-for="u in units" :key="u.id" :class="{ off: !u.active }">
            <span class="vis-uname">{{ u.name }}</span>
            <span class="adm-badge" :class="u.active ? 'ok' : ''">{{ u.active ? "Aktif" : "Nonaktif" }}</span>
            <button class="adm-ib" :aria-label="'Ubah nama ' + u.name" title="Ubah nama" @click="openUnit(u)"><Pencil :size="15" /></button>
            <button class="adm-ib" :aria-label="(u.active ? 'Nonaktifkan ' : 'Aktifkan ') + u.name" :title="u.active ? 'Nonaktifkan' : 'Aktifkan kembali'" @click="toggleUnit(u)"><Power :size="15" /></button>
          </li>
          <li v-if="!units.length" class="adm-hint">Belum ada unit.</li>
        </ul>
        <p class="adm-hint">Unit nonaktif tidak bisa dipilih untuk kunjungan baru; kunjungan lama tetap tersimpan.</p>
      </section>
    </aside>

    <Modal v-if="form" :width="640" :label="form.id ? 'Ubah kunjungan' : 'Daftarkan pasien'" @close="form = null">
      <form @submit.prevent="save">
        <h2 class="adm-modal-h">{{ form.id ? "Ubah kunjungan" : "Daftarkan pasien ke antrean" }}</h2>
        <div class="adm-form" style="margin-top: 12px">
          <div class="field"><label for="v-nr">Nomor rawat</label><input id="v-nr" v-model="form.no_rawat" class="input" required maxlength="100" :disabled="!!form.id" placeholder="2026/11/12/0001" autocomplete="off" />
            <span v-if="form.id" class="adm-hint">Tidak bisa diubah (menjadi kunci sesi konsultasi).</span></div>
          <div class="field"><label for="v-rm">No. rekam medis</label><input id="v-rm" v-model="form.patient_rm" class="input" required maxlength="40" autocomplete="off" /></div>
          <div class="field adm-full"><label for="v-nm">Nama pasien</label><input id="v-nm" v-model="form.patient_name" class="input" required maxlength="200" autocomplete="off" /></div>
          <div class="field"><label for="v-sx">Jenis kelamin</label><select id="v-sx" v-model="form.sex" class="input"><option value="L">Laki-laki</option><option value="P">Perempuan</option></select></div>
          <div class="field"><label for="v-bd">Tanggal lahir</label><input id="v-bd" v-model="form.birth_date" class="input" type="date" required :max="form.visit_date" /></div>
          <div class="field"><label for="v-un">Unit</label><select id="v-un" v-model="form.unit_id" class="input" required>
            <option v-for="u in units.filter((x) => x.active || x.id === form.unit_id)" :key="u.id" :value="u.id">{{ u.name }}</option></select></div>
          <div class="field"><label for="v-dr">Dokter</label><select id="v-dr" v-model="form.doctor_id" class="input" required>
            <option v-for="d in doctors" :key="d.id" :value="d.id">{{ d.display_name }}</option></select></div>
          <div class="field"><label for="v-dt">Tanggal kunjungan</label><input id="v-dt" v-model="form.visit_date" class="input" type="date" required /></div>
          <div class="field"><label for="v-tm">Jam (opsional)</label><input id="v-tm" v-model="form.visit_time" class="input" type="time" /></div>
          <div class="field adm-full"><label for="v-kl">Keluhan (opsional)</label><input id="v-kl" v-model="form.complaint" class="input" maxlength="300" autocomplete="off" /></div>
          <div class="field"><label for="v-st">Status</label><select id="v-st" v-model="form.state" class="input">
            <option value="menunggu">Menunggu</option><option value="belum_hadir">Belum hadir</option><option value="batal">Batal</option></select></div>
        </div>
        <p v-if="formErr" class="banner bad" role="alert" style="margin-top: 14px">{{ formErr }}</p>
        <div class="adm-modal-actions"><button type="button" class="btn" @click="form = null">Batal</button>
          <button class="btn btn-primary" :disabled="busy">{{ busy ? "Menyimpan…" : form.id ? "Simpan perubahan" : "Daftarkan" }}</button></div>
      </form>
    </Modal>

    <Modal v-if="unitForm" :width="440" :label="unitForm.id ? 'Ubah unit' : 'Tambah unit'" @close="unitForm = null">
      <form @submit.prevent="saveUnit">
        <h2 class="adm-modal-h">{{ unitForm.id ? "Ubah nama unit" : "Tambah unit" }}</h2>
        <div class="field" style="margin-top: 12px"><label for="un-n">Nama unit / poli</label><input id="un-n" v-model="unitForm.name" class="input" required maxlength="80" placeholder="Poli Penyakit Dalam" autocomplete="off" /></div>
        <p v-if="formErr" class="banner bad" role="alert" style="margin-top: 12px">{{ formErr }}</p>
        <div class="adm-modal-actions"><button type="button" class="btn" @click="unitForm = null">Batal</button><button class="btn btn-primary" :disabled="busy">Simpan</button></div>
      </form>
    </Modal>
  </div>
</template>

<style scoped>
.vis-head { flex-wrap: wrap; row-gap: 10px; }
.vis-ico { color: var(--purple-600); flex: none; }
.vis-in { height: 34px; font-size: 13px; width: auto; max-width: 180px; }
.vis-pad { padding: 0 20px 12px; }
.vis-act { white-space: nowrap; }
.vis-units { list-style: none; margin: 0; padding: 0; display: grid; gap: 6px; }
.vis-units li { display: flex; align-items: center; gap: 8px; }
.vis-units li.off .vis-uname { color: var(--muted); }
.vis-uname { flex: 1; font-weight: 600; font-size: 14px; }
</style>
