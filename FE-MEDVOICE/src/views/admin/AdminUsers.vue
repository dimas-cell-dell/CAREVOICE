<script setup>
// Manajemen pengguna. Tata letak dan alurnya mengikuti SIMRS: satu tabel dengan pencarian, filter role dan status, tombol
// "Permintaan reset" berlencana, "Tambah pengguna", dan menu aksi per baris (ubah data, atur role, reset kata sandi,
// buka kunci, nonaktifkan). `platform` = kelola akun platform (superadmin), bukan pengguna rumah sakit yang dipilih.
import { computed, onMounted, onUnmounted, ref, watch } from "vue";
import { ChevronLeft, ChevronRight, KeyRound, MoreHorizontal, Plus, RotateCcw, Search } from "lucide-vue-next";
import { api, can, errText } from "../../api.js";
import { noticeRef } from "../../net.js";
import { dateShort } from "../../format.js";
import Modal from "../../components/Modal.vue";
import SecretModal from "../../components/SecretModal.vue";
import ResetRequestsDialog from "./ResetRequestsDialog.vue";

const props = defineProps({ platform: Boolean, title: { type: String, default: "" } });
const emit = defineEmits(["changed"]);
const opt = () => ({ platform: props.platform });

const STATUS = { all: "Semua status", active: "Aktif", inactive: "Nonaktif", locked: "Terkunci", "must-change": "Wajib ganti kata sandi" };
const EMPTY = { id: null, display_name: "", email: "", nip: "", simrs_user_id: "", role: "", title: "", password: "" };

const data = ref(null), loading = ref(true), err = ref(""), notice = noticeRef();
const search = ref(""), role = ref("all"), status = ref("all"), page = ref(1), pageSize = ref(10);
const menu = ref(null), action = ref(null), form = ref(null), busy = ref(false), formErr = ref("");
const secret = ref(null), pending = ref(0), roleInfo = ref([]), pickedRole = ref("");

const isLocked = (u) => !!u.locked_until && new Date(u.locked_until) > new Date();
const clock = (iso) => new Date(iso).toLocaleTimeString("id-ID", { hour: "2-digit", minute: "2-digit", hour12: false }).replace(".", ":");

async function load() {
  loading.value = true;
  try { data.value = await api("/admin/users", opt()); err.value = ""; }
  catch (e) { err.value = errText(e); } finally { loading.value = false; }
}
async function loadPending() {
  try { pending.value = (await api("/admin/users/password-reset-requests", opt())).total || 0; } catch { pending.value = 0; }
}
const closeMenu = () => { menu.value = null; };
onMounted(() => { load(); loadPending(); document.addEventListener("click", closeMenu); window.addEventListener("scroll", closeMenu, true); window.addEventListener("resize", closeMenu); });
onUnmounted(() => { document.removeEventListener("click", closeMenu); window.removeEventListener("scroll", closeMenu, true); window.removeEventListener("resize", closeMenu); });

const roles = computed(() => data.value?.roles || []);
const label = (r) => data.value?.role_labels?.[r] || r;
const filtered = computed(() => {
  const q = search.value.trim().toLowerCase();
  return (data.value?.items || []).filter((u) => {
    if (q && !`${u.display_name} ${u.email || ""} ${u.nip || ""} ${u.username}`.toLowerCase().includes(q)) return false;
    if (role.value !== "all" && u.role !== role.value) return false;
    if (status.value === "active") return u.active && !isLocked(u);
    if (status.value === "inactive") return !u.active;
    if (status.value === "locked") return isLocked(u);
    if (status.value === "must-change") return u.active && u.must_change_password;
    return true;
  });
});
const isFiltered = computed(() => !!search.value.trim() || role.value !== "all" || status.value !== "all");
const pages = computed(() => Math.max(1, Math.ceil(filtered.value.length / pageSize.value)));
const rows = computed(() => filtered.value.slice((page.value - 1) * pageSize.value, page.value * pageSize.value));
watch([search, role, status, pageSize], () => { page.value = 1; });
watch(pages, (n) => { if (page.value > n) page.value = n; });
function resetFilters() { search.value = ""; role.value = "all"; status.value = "all"; }

// Menu aksi digambar di luar tabel (position: fixed) agar tidak terpotong wadah tabel yang bisa digulir.
function openMenu(u, e) {
  if (menu.value?.u.id === u.id) { menu.value = null; return; }
  const r = e.currentTarget.getBoundingClientRect(), w = 220, h = 230;
  menu.value = { u, left: Math.max(8, Math.min(r.right - w, window.innerWidth - w - 8)), top: r.bottom + h > window.innerHeight - 8 ? Math.max(8, r.top - h - 4) : r.bottom + 4 };
}
function open(kind, u) { menu.value = null; formErr.value = ""; action.value = { kind, u }; }

function openCreate() { formErr.value = ""; form.value = { ...EMPTY, role: roles.value[0] || "" }; }
function openEdit(u) {
  menu.value = null; formErr.value = "";
  form.value = { id: u.id, display_name: u.display_name, email: u.email || "", nip: u.nip || "", simrs_user_id: u.simrs_user_id || "", title: u.title || "", _orig: u };
}
async function saveForm() {
  const f = form.value; formErr.value = ""; busy.value = true;
  try {
    if (!f.id) {
      const r = await api("/admin/users", { method: "POST", ...opt(), json: {
        display_name: f.display_name, email: f.email.trim() || null, nip: f.nip.trim() || null,
        simrs_user_id: f.simrs_user_id.trim() || null, role: f.role, title: f.title.trim() || null, password: f.password || null } });
      form.value = null;
      if (r.temporary_password) secret.value = { title: "Akun dibuat", who: f.display_name, login: f.email.trim() || f.nip.trim(), pw: r.temporary_password };
      else notice.value = `Akun ${f.display_name} dibuat. Pengguna wajib mengganti kata sandi saat pertama kali masuk.`;
    } else {
      const o = f._orig, patch = {};          // kirim hanya yang berubah
      if (f.display_name !== o.display_name) patch.display_name = f.display_name;
      if ((f.email.trim() || null) !== (o.email || null)) patch.email = f.email.trim() || null;
      if ((f.nip.trim() || null) !== (o.nip || null)) patch.nip = f.nip.trim() || null;
      if (f.simrs_user_id.trim() && f.simrs_user_id.trim() !== o.simrs_user_id) patch.simrs_user_id = f.simrs_user_id.trim();
      if ((f.title.trim() || null) !== (o.title || null)) patch.title = f.title.trim() || null;
      if (Object.keys(patch).length) await api(`/admin/users/${f.id}`, { method: "PUT", json: patch, ...opt() });
      form.value = null; notice.value = "Perubahan disimpan.";
    }
    await load(); emit("changed");
  } catch (e) { formErr.value = errText(e); } finally { busy.value = false; }
}

async function openRoles(u) {
  open("roles", u); pickedRole.value = u.role;
  // Keterangan tiap role (deskripsi, izin) untuk membantu memilih; daftar kode + label sudah ada dari daftar pengguna.
  try { roleInfo.value = (await api("/admin/roles", opt())).roles; } catch { roleInfo.value = roles.value.map((code) => ({ code, label: label(code), name: code, description: "", permissions: [] })); }
}
async function confirmAction() {
  const { kind, u } = action.value; busy.value = true; formErr.value = "";
  try {
    if (kind === "roles") {
      if (pickedRole.value !== u.role) await api(`/admin/users/${u.id}`, { method: "PUT", json: { role: pickedRole.value }, ...opt() });
      notice.value = `Role ${u.display_name} diperbarui; izinnya langsung berlaku.`;
    } else if (kind === "reset") {
      const r = await api(`/admin/users/${u.id}/reset-password`, { method: "POST", json: {}, ...opt() });
      secret.value = { title: "Kata sandi direset", who: u.display_name, login: u.email || u.nip || u.username, pw: r.temporary_password };
      loadPending();
    } else if (kind === "delete") {
      await api(`/admin/users/${u.id}`, { method: "DELETE", ...opt() });
      notice.value = `Akun ${u.display_name} dihapus.`;
    } else if (kind === "unlock") {
      await api(`/admin/users/${u.id}/unlock`, { method: "POST", ...opt() });
      notice.value = `Kunci akun ${u.display_name} dibuka; kata sandinya tidak berubah.`;
    } else {
      await api(`/admin/users/${u.id}`, { method: "PUT", json: { active: !u.active }, ...opt() });
      notice.value = u.active ? `${u.display_name} dinonaktifkan; tidak bisa login lagi.` : `${u.display_name} diaktifkan kembali.`;
    }
    action.value = null; await load(); emit("changed");
  } catch (e) { formErr.value = errText(e); } finally { busy.value = false; }
}
</script>

<template>
  <div class="um">

    <section class="card um-card">
      <h2 v-if="title" class="um-title">{{ title }}</h2>
      <!-- Toolbar: filter di kiri, aksi di kanan -->
      <div class="um-toolbar">
        <label class="um-search"><Search :size="15" /><input v-model="search" class="input" placeholder="Cari nama, email, atau NIP" aria-label="Cari pengguna" /></label>
        <select v-model="role" class="input um-select" aria-label="Filter role">
          <option value="all">Semua role</option><option v-for="r in roles" :key="r" :value="r">{{ label(r) }}</option>
        </select>
        <select v-model="status" class="input um-select" aria-label="Filter status">
          <option v-for="(text, key) in STATUS" :key="key" :value="key">{{ text }}</option>
        </select>
        <button class="btn um-reset" :disabled="!isFiltered" title="Hapus filter" aria-label="Hapus filter" @click="resetFilters"><RotateCcw :size="15" /></button>
        <span class="um-grow" />
        <button class="btn" @click="action = { kind: 'requests' }"><KeyRound :size="15" />Permintaan reset<span v-if="pending" class="um-count">{{ pending }}</span></button>
        <button class="btn btn-primary" @click="openCreate"><Plus :size="15" />Tambah pengguna</button>
      </div>

      <p v-if="err" class="banner bad" role="alert"><span>{{ err }}</span></p>

      <div class="adm-scroll">
        <table class="um-table">
          <thead><tr><th>Pengguna</th><th>Role</th><th>Status</th><th>Login terakhir</th><th class="um-thact">Aksi</th></tr></thead>
          <tbody>
            <tr v-for="u in rows" :key="u.id">
              <td><div class="um-name">{{ u.display_name }}<span v-if="u.is_self" class="um-you"> (Anda)</span></div>
                <div class="um-sub adm-mono">{{ u.email || u.nip || "@" + u.username }}<template v-if="u.title"> · <span class="um-jab">{{ u.title }}</span></template></div></td>
              <td><span class="um-role">{{ label(u.role) }}</span></td>
              <td><div class="um-badges">
                <span v-if="!u.active" class="um-b bad">Nonaktif</span>
                <span v-if="isLocked(u)" class="um-b bad">Terkunci s.d. {{ clock(u.locked_until) }}</span>
                <span v-if="u.active && u.must_change_password" class="um-b line">Wajib ganti kata sandi</span>
                <span v-if="u.active && !isLocked(u) && !u.must_change_password" class="um-b">Aktif</span>
              </div></td>
              <td class="um-cell">{{ u.last_login_at ? dateShort(u.last_login_at) : "Belum pernah" }}</td>
              <td class="um-act" @click.stop>
                <button class="adm-ib" :aria-label="'Aksi untuk ' + u.display_name" aria-haspopup="menu" :aria-expanded="menu?.u.id === u.id" @click.stop="openMenu(u, $event)"><MoreHorizontal :size="18" /></button>
              </td>
            </tr>
            <tr v-if="!loading && !rows.length"><td colspan="5" class="adm-empty">{{ isFiltered ? "Tidak ada pengguna yang cocok dengan filter." : "Belum ada pengguna." }}</td></tr>
            <tr v-if="loading && !rows.length"><td colspan="5" class="adm-empty">Memuat…</td></tr>
          </tbody>
        </table>
      </div>

      <!-- Paginasi -->
      <div class="um-pager">
        <span class="muted">{{ filtered.length ? `${(page - 1) * pageSize + 1}–${Math.min(page * pageSize, filtered.length)} dari ${filtered.length}` : "0" }} pengguna</span>
        <span class="um-grow" />
        <label class="um-psize">Per halaman
          <select v-model.number="pageSize" class="input" aria-label="Jumlah baris per halaman"><option :value="10">10</option><option :value="20">20</option><option :value="50">50</option></select></label>
        <button class="btn um-pbtn" :disabled="page <= 1" aria-label="Halaman sebelumnya" @click="page--"><ChevronLeft :size="16" /></button>
        <span class="um-pnum">{{ page }} / {{ pages }}</span>
        <button class="btn um-pbtn" :disabled="page >= pages" aria-label="Halaman berikutnya" @click="page++"><ChevronRight :size="16" /></button>
      </div>
    </section>

    <!-- Menu aksi per baris -->
    <Teleport to="body">
      <div v-if="menu" class="adm-menu card" role="menu" :style="{ top: menu.top + 'px', left: menu.left + 'px' }" @click.stop>
        <button role="menuitem" @click="openEdit(menu.u)">Ubah data</button>
        <button v-if="can('user:manage')" role="menuitem" :disabled="menu.u.is_self" @click="openRoles(menu.u)">Atur role</button>
        <button role="menuitem" :disabled="menu.u.is_self" @click="open('reset', menu.u)">Reset kata sandi</button>
        <button v-if="isLocked(menu.u)" role="menuitem" @click="open('unlock', menu.u)">Buka kunci akun</button>
        <hr class="um-sep" />
        <button role="menuitem" :class="{ 'adm-danger': menu.u.active }" :disabled="menu.u.is_self" @click="open('status', menu.u)">{{ menu.u.active ? "Nonaktifkan" : "Aktifkan" }}</button>
        <!-- Hapus hanya untuk akun salah input yang belum pernah dipakai; akun yang sudah pernah login dinonaktifkan saja. -->
        <button v-if="!menu.u.last_login_at && !menu.u.is_self" role="menuitem" class="adm-danger" @click="open('delete', menu.u)">Hapus akun</button>
      </div>
    </Teleport>

    <!-- Tambah / ubah data -->
    <Modal v-if="form" :width="600" :label="form.id ? 'Ubah data pengguna' : 'Tambah pengguna'" @close="form = null">
      <form @submit.prevent="saveForm">
        <h2 class="adm-modal-h">{{ form.id ? "Ubah data pengguna" : "Tambah pengguna" }}</h2>
        <p class="muted">Isi minimal salah satu: email atau NIP. Itu dipakai untuk login.</p>
        <div class="adm-form" style="margin-top: 14px">
          <div class="field adm-full"><label for="u-n">Nama lengkap</label><input id="u-n" v-model="form.display_name" class="input" required maxlength="200" placeholder="dr. Budi Santoso, Sp.PD" /></div>
          <div class="field"><label for="u-e">Email</label><input id="u-e" v-model="form.email" class="input" type="email" autocomplete="off" placeholder="budi@rs.co.id" /></div>
          <div class="field"><label for="u-i">NIP</label><input id="u-i" v-model="form.nip" class="input" autocomplete="off" /></div>
          <div class="field"><label for="u-s">ID dokter di SIMRS</label><input id="u-s" v-model="form.simrs_user_id" class="input" autocomplete="off" placeholder="Kosong = otomatis" /></div>
          <div class="field"><label for="u-t">Jabatan (opsional)</label><input id="u-t" v-model="form.title" class="input" maxlength="80" placeholder="Dokter Umum, Sp.PD, Perawat…" /></div>
          <div v-if="!form.id" class="field"><label for="u-r">Role</label>
            <select id="u-r" v-model="form.role" class="input"><option v-for="r in roles" :key="r" :value="r">{{ label(r) }}</option></select></div>
          <div v-if="!form.id" class="field"><label for="u-p">Kata sandi awal</label>
            <input id="u-p" v-model="form.password" class="input" type="text" autocomplete="off" placeholder="Kosong = dibuat otomatis" />
            <span class="adm-hint">Minimal 10 karakter bila diisi. Pengguna wajib menggantinya saat login pertama.</span></div>
        </div>
        <p v-if="formErr" class="banner bad" role="alert" style="margin-top: 14px"><span>{{ formErr }}</span></p>
        <div class="adm-modal-actions"><button type="button" class="btn" @click="form = null">Batal</button>
          <button class="btn btn-primary" :disabled="busy">{{ busy ? "Menyimpan…" : form.id ? "Simpan" : "Tambah pengguna" }}</button></div>
      </form>
    </Modal>

    <!-- Atur role -->
    <Modal v-if="action?.kind === 'roles'" :width="520" label="Atur role" @close="action = null">
      <h2 class="adm-modal-h">Atur role</h2>
      <p class="muted">Role menentukan menu dan aksi yang boleh dilakukan <b>{{ action.u.display_name }}</b>. Setiap pengguna memakai satu role; perubahan langsung berlaku.</p>
      <div class="um-roles" role="radiogroup" aria-label="Pilih role">
        <label v-for="r in roleInfo" :key="r.code" class="um-ropt" :class="{ on: pickedRole === r.code }">
          <input v-model="pickedRole" type="radio" name="um-role" :value="r.code" />
          <span><b>{{ r.label }}</b> <small class="adm-mono">{{ r.name }}</small><small v-if="r.description">{{ r.description }}</small><small>{{ r.permissions.length }} izin</small></span>
        </label>
      </div>
      <p v-if="formErr" class="banner bad" role="alert" style="margin-top: 12px"><span>{{ formErr }}</span></p>
      <div class="adm-modal-actions"><button class="btn" @click="action = null">Batal</button>
        <button class="btn btn-primary" :disabled="busy || pickedRole === action.u.role" @click="confirmAction">{{ busy ? "Menyimpan…" : "Simpan role" }}</button></div>
    </Modal>

    <!-- Reset / buka kunci / status -->
    <Modal v-if="['reset', 'unlock', 'status', 'delete'].includes(action?.kind)" :width="460" label="Konfirmasi" @close="action = null">
      <h2 class="adm-modal-h">{{ action.kind === "delete" ? "Hapus akun?" : action.kind === "reset" ? "Reset kata sandi?" : action.kind === "unlock" ? "Buka kunci akun?" : action.u.active ? "Nonaktifkan akun?" : "Aktifkan akun?" }}</h2>
      <p class="muted">
        <template v-if="action.kind === 'delete'">Akun <b>{{ action.u.display_name }}</b> belum pernah dipakai dan akan dihapus permanen; tidak bisa dikembalikan. Pakai ini hanya untuk akun yang salah dibuat. Akun yang sudah pernah dipakai tidak bisa dihapus, cukup dinonaktifkan.</template>
        <template v-else-if="action.kind === 'reset'">Kata sandi <b>{{ action.u.display_name }}</b> diganti dengan kata sandi sementara yang ditampilkan sekali. Semua sesi login akun ini berakhir, dan pemiliknya wajib membuat kata sandi baru saat masuk.</template>
        <template v-else-if="action.kind === 'unlock'"><b>{{ action.u.display_name }}</b> terkunci karena gagal login berulang. Setelah dibuka, ia bisa mencoba masuk lagi dengan kata sandi yang sama.</template>
        <template v-else-if="action.u.active"><b>{{ action.u.display_name }}</b> tidak akan bisa login. Riwayat dan datanya tetap tersimpan.</template>
        <template v-else><b>{{ action.u.display_name }}</b> bisa login lagi dengan kata sandi yang sama seperti sebelumnya.</template>
      </p>
      <p v-if="formErr" class="banner bad" role="alert" style="margin-top: 12px"><span>{{ formErr }}</span></p>
      <div class="adm-modal-actions"><button class="btn" @click="action = null">Batal</button>
        <button class="btn" :class="action.kind === 'delete' || (action.kind === 'status' && action.u.active) ? 'btn-danger' : 'btn-primary'" :disabled="busy" @click="confirmAction">{{ busy ? "Memproses…" : action.kind === "delete" ? "Ya, hapus permanen" : "Ya, lanjutkan" }}</button></div>
    </Modal>

    <ResetRequestsDialog v-if="action?.kind === 'requests'" :platform="platform" @close="action = null" @decided="loadPending(); load(); emit('changed')" />
    <SecretModal v-if="secret" v-bind="secret" @close="secret = null" />
  </div>
</template>

<style scoped>
.um { display: grid; gap: 12px; }
.um-card { padding: 16px; display: grid; gap: 14px; }
.um-title { font-size: 16px; font-weight: 700; margin: 0; }
.um-toolbar { display: flex; align-items: center; gap: 8px; flex-wrap: wrap; }
.um-toolbar .input, .um-toolbar .btn { height: 36px; font-size: 13px; }
.um-search { position: relative; display: flex; align-items: center; flex: 1 1 220px; max-width: 320px; }
.um-search svg { position: absolute; left: 10px; color: var(--subtle); pointer-events: none; }
.um-search .input { padding-left: 32px; }
.um-select { width: auto; min-width: 150px; }
.um-reset { width: 36px; padding: 0; }
.um-grow { flex: 1; }
.um-count { display: inline-grid; place-items: center; min-width: 20px; height: 20px; padding: 0 6px; border-radius: 999px; background: var(--danger); color: #fff; font-size: 11px; font-weight: 700; }

.um-table { width: 100%; border-collapse: collapse; min-width: 720px; }
.um-table th { text-align: left; font-size: 13px; font-weight: 600; color: var(--muted); padding: 10px 12px; border-bottom: 1px solid var(--border); white-space: nowrap; }
.um-table td { padding: 10px 12px; border-bottom: 1px solid var(--border); vertical-align: middle; }
.um-table tbody tr:hover td { background: var(--bg); }
.um-thact { width: 56px; }
.um-name { font-weight: 600; }
.um-you { color: var(--muted); font-weight: 400; }
.um-sub { color: var(--muted); font-size: 12px; }
.um-jab { font-family: var(--font, inherit); }
.um-role { display: inline-flex; padding: 2px 10px; border-radius: 999px; border: 1px solid var(--border); font-size: 12px; font-weight: 600; }
.um-badges { display: flex; flex-wrap: wrap; gap: 4px; }
.um-b { display: inline-flex; padding: 2px 10px; border-radius: 999px; font-size: 12px; font-weight: 600; background: var(--bg); color: var(--muted); border: 1px solid transparent; white-space: nowrap; }
.um-b.bad { background: var(--danger-bg); color: var(--danger); }
.um-b.line { background: none; border-color: var(--border); color: var(--ink); }
.um-cell { color: var(--muted); font-size: 13px; white-space: nowrap; }
.um-act { text-align: right; }
.um-sep { border: 0; border-top: 1px solid var(--border); margin: 4px 0; }

.um-pager { display: flex; align-items: center; gap: 8px; flex-wrap: wrap; font-size: 13px; }
.um-psize { display: inline-flex; align-items: center; gap: 8px; color: var(--muted); }
.um-psize .input { height: 32px; width: auto; font-size: 13px; }
.um-pbtn { width: 32px; height: 32px; padding: 0; }
.um-pnum { min-width: 48px; text-align: center; color: var(--muted); }

.um-roles { display: grid; gap: 8px; margin-top: 14px; max-height: 50vh; overflow-y: auto; }
.um-ropt { display: flex; gap: 10px; align-items: flex-start; padding: 10px 12px; border: 1px solid var(--border); border-radius: var(--radius-sm); cursor: pointer; }
.um-ropt.on { border-color: var(--purple-500); background: var(--purple-50); }
.um-ropt input { margin-top: 3px; accent-color: var(--purple-600); }
.um-ropt span { display: grid; }
.um-ropt small { color: var(--muted); font-size: 12px; }
</style>
