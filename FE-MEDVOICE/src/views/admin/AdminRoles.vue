<script setup>
// Role & izin. Tata letak dan alurnya mengikuti SIMRS: daftar role di kiri; di kanan detail role terpilih dan seluruh
// izin dikelompokkan per sumber daya dengan kotak centang, disimpan dengan tombol "Simpan izin". Role baru dibuat dengan
// kode + nama tampilan tanpa izin, lalu izinnya diatur. Role bawaan terkunci. Server memeriksa izin di setiap endpoint.
import { computed, onMounted, ref, watch } from "vue";
import { Pencil, Plus, Trash2 } from "lucide-vue-next";
import { api, auth, can, errText } from "../../api.js";
import Modal from "../../components/Modal.vue";

// Nama kelompok izin = bagian sebelum ":" pada kode izin.
const GROUP = { queue: "Antrean", session: "Sesi konsultasi", soap: "SOAP", visit: "Kunjungan & unit", user: "Pengguna", role: "Role & izin",
  integration: "Integrasi SIMRS", settings: "Pengaturan", audit: "Log audit", hospital: "Rumah sakit (platform)", system: "Sistem (platform)" };
const CLINICAL = ["queue:view", "session:record", "session:read", "soap:edit", "soap:approve", "soap:submit"];

const roles = ref([]), perms = ref([]), canManage = ref(false), selectedCode = ref(null);
const loading = ref(true), err = ref("");
const picked = ref(new Set()), saving = ref(false), saveErr = ref(""), savedOk = ref(false);
const create = ref(null), edit = ref(null), del = ref(null), busy = ref(false), formErr = ref("");

async function load(keep) {
  try {
    const r = await api("/admin/roles");
    roles.value = r.roles; perms.value = r.permissions; canManage.value = r.can_manage; err.value = "";
    if (!roles.value.some((x) => x.code === (keep ?? selectedCode.value))) selectedCode.value = (roles.value.find((x) => x.code === auth.me?.role) || roles.value[0])?.code ?? null;
    else if (keep) selectedCode.value = keep;
  } catch (e) { err.value = errText(e); } finally { loading.value = false; }
}
onMounted(() => load());

const selected = computed(() => roles.value.find((r) => r.code === selectedCode.value) || null);
watch(selected, (r) => { picked.value = new Set(r?.permissions || []); saveErr.value = ""; savedOk.value = false; }, { immediate: true });

const locked = computed(() => !selected.value || selected.value.is_system || !canManage.value);
// Izin dikelompokkan per sumber daya; role platform (superadmin) juga menampilkan izin miliknya yang di luar katalog RS.
const groups = computed(() => {
  const known = new Map(perms.value.map((p) => [p.code, p]));
  for (const code of selected.value?.permissions || []) if (!known.has(code)) known.set(code, { code, label: code, description: "" });
  const map = new Map();
  for (const p of known.values()) { const g = p.code.split(":")[0]; map.set(g, [...(map.get(g) || []), p]); }
  return [...map];
});
const total = computed(() => groups.value.reduce((n, [, items]) => n + items.length, 0));
// Izin administratif hanya bisa diberikan oleh orang yang memegangnya sendiri (server menolak dengan ROLE_ESCALATION).
const grantable = (code) => CLINICAL.includes(code) || can(code) || can("hospital:manage");
const dirty = computed(() => {
  const cur = selected.value?.permissions || [];
  return picked.value.size !== cur.length || cur.some((c) => !picked.value.has(c));
});

function toggle(codes, on) {
  savedOk.value = false;
  const next = new Set(picked.value);
  for (const c of codes) { if (!grantable(c)) continue; on ? next.add(c) : next.delete(c); }
  picked.value = next;
}
const groupState = (items) => { const n = items.filter((p) => picked.value.has(p.code)).length; return { all: n === items.length, some: n > 0 && n < items.length }; };

async function savePermissions() {
  const r = selected.value; saveErr.value = ""; saving.value = true;
  try {
    await api("/admin/roles/" + encodeURIComponent(r.code), { method: "PUT", json: { permissions: [...picked.value].sort() } });
    await load(r.code); savedOk.value = true;
  } catch (e) { saveErr.value = errText(e); } finally { saving.value = false; }
}

function openCreate() { formErr.value = ""; create.value = { name: "", label: "", description: "" }; }
async function doCreate() {
  const f = create.value; formErr.value = ""; busy.value = true;
  try {
    const r = await api("/admin/roles", { method: "POST", json: { name: f.name.trim().toLowerCase(), label: f.label.trim(), description: f.description.trim() } });
    create.value = null; await load(r.code);
  } catch (e) { formErr.value = errText(e); } finally { busy.value = false; }
}
function openEdit() { formErr.value = ""; edit.value = { label: selected.value.label, description: selected.value.description || "" }; }
async function doEdit() {
  const r = selected.value, f = edit.value; formErr.value = ""; busy.value = true;
  try {
    await api("/admin/roles/" + encodeURIComponent(r.code), { method: "PUT", json: { label: f.label.trim(), description: f.description.trim() } });
    edit.value = null; await load(r.code);
  } catch (e) { formErr.value = errText(e); } finally { busy.value = false; }
}
async function doDelete() {
  const r = del.value; busy.value = true; formErr.value = "";
  try { await api("/admin/roles/" + encodeURIComponent(r.code), { method: "DELETE" }); del.value = null; selectedCode.value = null; await load(); }
  catch (e) { formErr.value = errText(e); } finally { busy.value = false; }
}
</script>

<template>
  <div class="rm-page">
    <p class="rm-lead">Kelola role dan izin yang dimilikinya. Setiap menu dan aksi di MedVoice dijaga oleh izin; perubahan izin langsung berlaku untuk semua pengguna role tersebut.</p>
    <p v-if="err" class="banner bad" role="alert"><span>{{ err }}</span></p>
    <p v-else-if="loading" class="muted">Memuat…</p>

    <div v-else class="rm-grid">
      <!-- Daftar role -->
      <section class="card rm-list" aria-label="Daftar role">
        <header class="rm-listhead"><h2>Role</h2>
          <button v-if="canManage" class="btn rm-add" aria-label="Tambah role" title="Tambah role" @click="openCreate"><Plus :size="16" /></button></header>
        <div class="rm-items" role="listbox" aria-label="Pilih role">
          <button v-for="r in roles" :key="r.code" class="rm-item" :class="{ on: r.code === selectedCode }" role="option" :aria-selected="r.code === selectedCode" @click="selectedCode = r.code">
            <span class="rm-itext"><b>{{ r.label }}</b><small class="adm-mono">{{ r.name }}</small></span>
            <span v-if="r.code === auth.me?.role" class="rm-tag rm-mine">Role Anda</span>
            <span v-else-if="r.is_system" class="rm-tag">Bawaan</span>
          </button>
        </div>
      </section>

      <!-- Role terpilih -->
      <div v-if="selected" class="rm-main">
        <div class="rm-detail">
          <div class="rm-dtext">
            <div class="rm-dtitle"><h2>{{ selected.label }}</h2><span v-if="selected.is_system" class="rm-tag">Bawaan</span><span v-if="selected.code === auth.me?.role" class="rm-tag rm-mine">Role Anda</span>
              <span class="rm-users">{{ selected.scope === "platform" ? "Berlaku di semua rumah sakit" : selected.users + " pengguna" }}</span></div>
            <p class="adm-mono rm-code">{{ selected.name }}</p>
            <p v-if="selected.description" class="muted rm-desc">{{ selected.description }}</p>
          </div>
          <div v-if="canManage && !selected.is_system" class="rm-dact">
            <button class="btn" @click="openEdit"><Pencil :size="15" />Ubah detail</button>
            <button class="btn" :disabled="selected.users > 0" :title="selected.users ? 'Masih dipakai pengguna; pindahkan mereka ke role lain dulu' : 'Hapus role'" @click="del = selected; formErr = ''"><Trash2 :size="15" />Hapus</button>
          </div>
        </div>

        <section class="card rm-perm" aria-label="Izin role">
          <header class="rm-permhead">
            <div><h2>Izin</h2>
              <p class="muted">{{ selected.scope === "platform" ? `Memegang semua izin (${picked.size}) di rumah sakit mana pun; tidak dapat diubah.` : selected.is_system ? "Izin role bawaan tidak dapat diubah." : !canManage ? "Anda tidak memegang izin untuk mengubah role." : `${picked.size} dari ${total} izin dipilih.` }}</p></div>
            <button v-if="!locked" class="btn btn-primary" :disabled="!dirty || saving" @click="savePermissions">{{ saving ? "Menyimpan…" : "Simpan izin" }}</button>
          </header>
          <div class="rm-groups">
            <fieldset v-for="[g, items] in groups" :key="g" class="rm-group">
              <legend>
                <label class="rm-check"><input type="checkbox" :checked="groupState(items).all" :indeterminate.prop="groupState(items).some" :disabled="locked || saving" @change="toggle(items.map((p) => p.code), $event.target.checked)" />
                  <span class="rm-gname">{{ GROUP[g] || g }}</span></label>
              </legend>
              <label v-for="p in items" :key="p.code" class="rm-check rm-sub" :class="{ off: !locked && !grantable(p.code) }">
                <input type="checkbox" :checked="picked.has(p.code)" :disabled="locked || saving || !grantable(p.code)" @change="toggle([p.code], $event.target.checked)" />
                <span class="rm-ptext"><b>{{ p.label }}</b><small class="adm-mono">{{ p.code }}</small>
                  <small v-if="p.description">{{ p.description }}</small>
                  <small v-if="!locked && !grantable(p.code)" class="rm-warn">Anda tidak memegang izin ini, jadi tidak bisa memberikannya.</small></span>
              </label>
            </fieldset>
          </div>
          <footer v-if="saveErr || savedOk" class="rm-permfoot">
            <p v-if="saveErr" class="rm-err" role="alert">{{ saveErr }}</p>
            <p v-else class="muted" role="status">Izin tersimpan.</p>
          </footer>
        </section>
      </div>
      <p v-else class="muted">Belum ada role. Tambahkan role baru untuk mulai.</p>
    </div>

    <!-- Tambah role -->
    <Modal v-if="create" :width="480" label="Tambah role" @close="create = null">
      <form @submit.prevent="doCreate">
        <h2 class="adm-modal-h">Tambah role</h2>
        <p class="muted">Role baru dibuat tanpa izin. Atur izinnya setelah role tersimpan.</p>
        <div class="rm-form">
          <div class="field"><label for="rm-name">Kode role</label>
            <input id="rm-name" v-model="create.name" class="input adm-mono" required maxlength="40" pattern="[a-zA-Z][a-zA-Z0-9_]{1,39}" placeholder="perawat_igd" autocomplete="off" />
            <span class="adm-hint">Huruf kecil, angka, atau garis bawah. Tidak dapat diubah setelah dibuat.</span></div>
          <div class="field"><label for="rm-label">Nama tampilan</label>
            <input id="rm-label" v-model="create.label" class="input" maxlength="60" placeholder="Perawat IGD" autocomplete="off" />
            <span class="adm-hint">Kosongkan untuk memakai kode role.</span></div>
          <div class="field"><label for="rm-desc">Deskripsi</label>
            <input id="rm-desc" v-model="create.description" class="input" maxlength="300" autocomplete="off" /></div>
        </div>
        <p v-if="formErr" class="banner bad" role="alert" style="margin-top: 14px"><span>{{ formErr }}</span></p>
        <div class="adm-modal-actions"><button type="button" class="btn" @click="create = null">Batal</button>
          <button class="btn btn-primary" :disabled="busy">{{ busy ? "Menyimpan…" : "Tambah role" }}</button></div>
      </form>
    </Modal>

    <!-- Ubah detail -->
    <Modal v-if="edit" :width="480" label="Ubah detail role" @close="edit = null">
      <form @submit.prevent="doEdit">
        <h2 class="adm-modal-h">Ubah detail role</h2>
        <p class="muted">Kode role <span class="adm-mono">{{ selected.name }}</span> tidak dapat diubah karena dirujuk akun pengguna dan catatan audit.</p>
        <div class="rm-form">
          <div class="field"><label for="rm-el">Nama tampilan</label><input id="rm-el" v-model="edit.label" class="input" required maxlength="60" autocomplete="off" /></div>
          <div class="field"><label for="rm-ed">Deskripsi</label><input id="rm-ed" v-model="edit.description" class="input" maxlength="300" autocomplete="off" /></div>
        </div>
        <p v-if="formErr" class="banner bad" role="alert" style="margin-top: 14px"><span>{{ formErr }}</span></p>
        <div class="adm-modal-actions"><button type="button" class="btn" @click="edit = null">Batal</button>
          <button class="btn btn-primary" :disabled="busy">{{ busy ? "Menyimpan…" : "Simpan" }}</button></div>
      </form>
    </Modal>

    <!-- Hapus -->
    <Modal v-if="del" :width="460" label="Hapus role" @close="del = null">
      <h2 class="adm-modal-h">Hapus role {{ del.label }}?</h2>
      <p class="muted">Role ini tidak dipakai pengguna mana pun. Setelah dihapus, role tidak bisa dipilih lagi.</p>
      <p v-if="formErr" class="banner bad" role="alert" style="margin-top: 12px"><span>{{ formErr }}</span></p>
      <div class="adm-modal-actions"><button class="btn" @click="del = null">Batal</button><button class="btn btn-danger" :disabled="busy" @click="doDelete">{{ busy ? "Menghapus…" : "Ya, hapus" }}</button></div>
    </Modal>
  </div>
</template>

<style scoped>
.rm-tag.rm-mine { background: var(--purple-100); color: var(--purple-700); }
.rm-page { display: grid; gap: 16px; }
.rm-lead { color: var(--muted); font-size: 14px; margin: 0; max-width: 760px; }
.rm-grid { display: grid; grid-template-columns: 288px minmax(0, 1fr); gap: 16px; align-items: start; }
@media (max-width: 1000px) { .rm-grid { grid-template-columns: 1fr; } }

.rm-list { position: sticky; top: 16px; max-height: calc(100vh - 140px); display: flex; flex-direction: column; }
@media (max-width: 1000px) { .rm-list { position: static; max-height: none; } }
.rm-listhead { display: flex; align-items: center; justify-content: space-between; padding: 16px 16px 10px; }
.rm-listhead h2 { font-size: 16px; font-weight: 700; margin: 0; }
.rm-add { width: 32px; height: 32px; padding: 0; }
.rm-items { display: grid; gap: 2px; padding: 0 8px 10px; overflow-y: auto; }
.rm-item { display: flex; align-items: center; gap: 8px; width: 100%; padding: 8px 10px; border: 0; background: none; border-radius: 8px; text-align: left; cursor: pointer; }
.rm-item:hover { background: var(--bg); }
.rm-item.on { background: var(--purple-100); }
.rm-itext { display: grid; min-width: 0; flex: 1; }
.rm-itext b { font-weight: 600; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
.rm-itext small { color: var(--muted); font-size: 12px; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
.rm-tag { flex: none; padding: 2px 8px; border-radius: 999px; background: var(--bg); border: 1px solid var(--border); color: var(--muted); font-size: 11px; font-weight: 600; }

.rm-main { display: grid; gap: 16px; min-width: 0; }
.rm-detail { display: flex; align-items: flex-start; justify-content: space-between; gap: 16px; flex-wrap: wrap; }
.rm-dtext { min-width: 0; }
.rm-dtitle { display: flex; align-items: center; gap: 8px; flex-wrap: wrap; }
.rm-dtitle h2 { font-size: 20px; font-weight: 700; margin: 0; }
.rm-users { color: var(--muted); font-size: 13px; }
.rm-code { color: var(--muted); font-size: 12px; margin: 2px 0 0; }
.rm-desc { margin: 6px 0 0; font-size: 14px; }
.rm-dact { display: flex; gap: 8px; }

.rm-permhead { display: flex; align-items: flex-start; justify-content: space-between; gap: 16px; padding: 18px 20px 14px; border-bottom: 1px solid var(--border); }
.rm-permhead h2 { font-size: 16px; font-weight: 700; margin: 0; }
.rm-permhead p { margin: 2px 0 0; font-size: 13px; }
.rm-groups { display: grid; grid-template-columns: repeat(auto-fill, minmax(260px, 1fr)); gap: 22px 24px; padding: 20px; }
.rm-group { border: 0; margin: 0; padding: 0; display: grid; gap: 10px; align-content: start; min-width: 0; }
.rm-group legend { padding: 0; margin-bottom: 2px; }
.rm-check { display: flex; align-items: flex-start; gap: 10px; cursor: pointer; }
.rm-check input { margin-top: 3px; flex: none; width: 16px; height: 16px; accent-color: var(--purple-600); }
.rm-check input:disabled { cursor: not-allowed; }
.rm-gname { font-weight: 700; font-size: 14px; }
.rm-sub { padding-left: 26px; }
.rm-sub.off { opacity: .6; cursor: not-allowed; }
.rm-ptext { display: grid; min-width: 0; }
.rm-ptext b { font-weight: 600; font-size: 14px; }
.rm-ptext small { color: var(--muted); font-size: 12px; }
.rm-warn { color: var(--warning) !important; }
.rm-permfoot { padding: 12px 20px; border-top: 1px solid var(--border); }
.rm-permfoot p { margin: 0; font-size: 13px; }
.rm-err { color: var(--danger); }
.rm-form { display: grid; gap: 14px; margin-top: 16px; }
</style>
