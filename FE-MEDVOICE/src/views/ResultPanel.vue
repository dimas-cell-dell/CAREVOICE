<script setup>
import { computed, nextTick, onBeforeUnmount, onMounted, ref, watch } from "vue";
import { ChevronDown, ChevronUp, Copy, Link2, Pencil, Plus, ShieldCheck, Sparkles, Trash2, X } from "lucide-vue-next";
import { api, can, errText } from "../api.js";
import { net } from "../net.js";
import { FIELD } from "../fields.js";
import { clockHM, dur, initials, mmss, sexAge } from "../format.js";
import ChatBubble from "../components/ChatBubble.vue";
import ClinicalItems from "../components/ClinicalItems.vue";
import CodesPanel from "../components/CodesPanel.vue";
import Modal from "../components/Modal.vue";
import { notifyParent } from "../widget.js";
import { markerParts, MAX_PERIOD_ORDER, moveBlock, normalizePeriods, periodBlocks, setLabel, subjectiveText } from "../periods.js";
import TranscriptSummary from "../components/TranscriptSummary.vue";
import SubmittedPanel from "./SubmittedPanel.vue";

const props = defineProps({ session: Object });
const emit = defineEmits(["step", "reload", "next"]);
const id = () => props.session.id;

const EMPTY = "Tidak disebutkan";
const NOTICE = {
  stt_kosong_isi_manual: "Transkrip kosong. Isi SOAP secara manual.",
  json_llm_rusak_isi_manual: "Ekstraksi otomatis gagal dua kali. Isi SOAP secara manual.",
  kualitas_draft_rendah: "Kualitas draft rendah (banyak butir ditolak validator). Periksa dengan teliti.",
  pipeline_gagal_isi_manual: "Pemrosesan otomatis tidak berjalan (layanan AI tidak aktif atau gagal). Isi SOAP secara manual di tab SOAP, lalu setujui dan kirim seperti biasa.",
  transkrip_sudah_dihapus_sesuai_retensi: "Transkrip sudah dihapus sesuai kebijakan retensi.",
};
const SECTIONS = [["S", "Subjektif", "info"], ["O", "Objektif", "teal"], ["A", "Assessment", "warning"], ["P", "Plan", "purple"]];

const review = ref(null), loadErr = ref(""), tab = ref("info"), selectedItem = ref(null);
const draft = ref([]), lastSaved = ref(""), savedAt = ref(null), saveErr = ref("");
const ack = ref(false), busy = ref(false), actErr = ref(""), confirm = ref(false), copied = ref(false), sEdit = ref(false);
let uid = 0, timer = null, chain = Promise.resolve();

// Jejak sesi: siapa melakukan apa dan kapan pada sesi ini (tanpa isi transkrip/SOAP). Dimuat saat tabnya dibuka.
const TRAIL = { "session.create": "Sesi dibuat (persetujuan pasien tercatat)", "audio.upload": "Audio diunggah", "session.finish": "Rekaman diselesaikan",
  "audio.deleted": "Audio dihapus setelah transkripsi", "soap.ai_generated": "Draf SOAP disusun AI", "review.view": "Hasil dibuka untuk ditinjau",
  "code.set": "Kode dipilih", "soap.edit": "SOAP diedit", "soap.approve": "SOAP disetujui", "simrs.submit": "SOAP dikirim ke SIMRS", "simrs.submit_failed": "Pengiriman ke SIMRS gagal" };
const WHO = { user: "Pengguna", api_client: "SIMRS (kunci API)", system: "Sistem", ai: "AI" };
const trail = ref(null), trailErr = ref("");
async function loadTrail() {
  trailErr.value = "";
  try { trail.value = await api(`/sessions/${id()}/audit`); } catch (e) { trailErr.value = errText(e); }
}

const status = computed(() => review.value?.session.status);
// Tanpa izin soap:edit SOAP hanya bisa dibaca; menyetujui dan mengirim butuh soap:approve + soap:submit (server menegakkannya).
const mayFinalize = can("soap:approve") && can("soap:submit");
const readOnly = computed(() => status.value === "approved" || status.value === "submitted" || !can("soap:edit"));
const items = computed(() => review.value?.items || []);
const codes = computed(() => review.value?.codes || []);
const segs = computed(() => review.value?.transcript.segments || []);
const coded = computed(() => items.value.filter((i) => codes.value.some((c) => c.item_id === i.id)));
const patient = computed(() => props.session.patient);
const flagged = computed(() => draft.value.filter((r) => r.flagged && r.text.trim() && r.text !== EMPTY).length);
const step = computed(() => (status.value === "submitted" ? 7 : status.value === "approved" ? 6 : ({ transkrip: 2, info: 3, soap: 5, kode: 5 }[tab.value] || 5)));
watch(step, (v) => emit("step", v), { immediate: true });

const STATUS_PILL = {
  review: ["pill-warning", "Draft AI · perlu review"], failed: ["pill-danger", "Isi manual"], approved: ["pill-success", "Disetujui"], submitted: ["pill-info", "Terkirim"],
};

async function load() {
  loadErr.value = "";
  try {
    review.value = await api(`/sessions/${id()}/review`);
    initDraft();
    notifyParent("review_loaded", id(), status.value);
    if (status.value === "submitted") tab.value = "done";
    else if (readOnly.value || !items.value.length) tab.value = "soap";
  } catch (e) { loadErr.value = errText(e); }
}
onMounted(load);
// Suntingan SOAP yang belum tersimpan: disimpan saat meninggalkan halaman, dicoba lagi otomatis saat koneksi pulih,
// dan browser memperingatkan sebelum tab ditutup/dimuat ulang.
const unsaved = () => !readOnly.value && !!review.value && dirty.value;
const guard = (e) => { if (unsaved()) { e.preventDefault(); e.returnValue = ""; } };
onMounted(() => window.addEventListener("beforeunload", guard));
onBeforeUnmount(() => { clearTimeout(timer); window.removeEventListener("beforeunload", guard); if (unsaved()) save().catch(() => {}); });
watch(() => [net.serverDown, net.online], ([down, online]) => { if (!down && online && unsaved()) save().catch(() => {}); });

// ---------- draft SOAP (autosimpan)
function initDraft() {
  const all = review.value.soap?.sentences || [];
  draft.value = [];
  for (const [sec] of SECTIONS) {
    const mine = all.filter((s) => s.section === sec);
    let rows = mine.filter((s) => !(s.text === EMPTY && !s.evidence_item_ids.length && mine.length > 1));
    if (!rows.length) rows = [blank(sec, EMPTY)];
    rows.forEach((r) => draft.value.push({ uid: ++uid, period_label: "", period_order: 0, ...r }));
  }
  setS(normalizePeriods(sRows()));
  sEdit.value = !sRows().some(real);
  lastSaved.value = snapshot();
  savedAt.value = review.value.soap?.source === "dokter" ? new Date() : null;
}
const real = (r) => r.text.trim() && r.text.trim() !== EMPTY;
const blank = (section, text = "", period_label = "", period_order = 0) => ({ id: null, section, text, evidence_item_ids: [], flagged: false, is_ai_suspicion: false, period_label, period_order });
// Periode hanya berlaku untuk Subjektif; bagian lain selalu dikirim tanpa judul/nomor periode (CHECK migrasi 000011).
const period = (r) => (r.section === "S" ? { period_label: (r.period_label || "").trim(), period_order: r.period_order || 0 } : {});
const snapshot = () => JSON.stringify(draft.value.filter((r) => r.text.trim()).map((r) => [r.section, r.text.trim(), r.section === "S" ? (r.period_label || "").trim() : "", r.section === "S" ? r.period_order || 0 : 0]));
const dirty = computed(() => snapshot() !== lastSaved.value);
watch(draft, () => {
  if (readOnly.value || !dirty.value) return;
  clearTimeout(timer); timer = setTimeout(() => save().catch(() => {}), 2500);
}, { deep: true });

function reconcile(d) {                      // server membuat id baru tiap versi: PUT berikutnya WAJIB memakai id terbaru
  for (const [sec] of SECTIONS) {
    const server = d.sentences.filter((s) => s.section === sec && s.text !== EMPTY);
    const mine = draft.value.filter((r) => r.section === sec && real(r));
    mine.forEach((r, i) => { const s = server[i]; if (s && s.text === r.text.trim()) Object.assign(r, { id: s.id, flagged: s.flagged, is_ai_suspicion: s.is_ai_suspicion, evidence_item_ids: s.evidence_item_ids }); });
    if (!mine.length) { const e = draft.value.find((r) => r.section === sec && r.text.trim() === EMPTY); const s = d.sentences.find((x) => x.section === sec); if (e && s) e.id = s.id; }
  }
}

function save(force = false) {
  clearTimeout(timer);
  const run = async () => {
    const snap = snapshot();
    if (!force && snap === lastSaved.value) return review.value.soap;
    const sentences = draft.value.filter((r) => r.text.trim()).map((r) => ({ id: r.id, section: r.section, text: r.text.trim(), ...period(r) }));
    try {
      const d = await api(`/sessions/${id()}/soap`, { method: "PUT", json: { sentences } });
      review.value.soap = d; lastSaved.value = snap; savedAt.value = new Date(); saveErr.value = "";
      reconcile(d);
      return d;
    } catch (e) { saveErr.value = errText(e); throw e; }
  };
  const p = chain.then(run);
  chain = p.catch(() => {});
  return p;
}

const addRow = (sec) => draft.value.splice(draft.value.map((r) => r.section).lastIndexOf(sec) + 1, 0, { uid: ++uid, ...blank(sec) });
function delRow(r) {
  const i = draft.value.indexOf(r);
  draft.value.splice(i, 1);
  if (!draft.value.some((x) => x.section === r.section)) draft.value.splice(i, 0, { uid: ++uid, ...blank(r.section, EMPTY) });
  if (r.section === "S") setS(normalizePeriods(sRows()));
}

// ---------- Subjektif per periode: blok berjudul, tiap kalimat tetap satu baris berbukti
const sRows = () => draft.value.filter((r) => r.section === "S");
const setS = (rows) => { draft.value = [...rows, ...draft.value.filter((r) => r.section !== "S")]; };
const sBlocks = computed(() => periodBlocks(sRows()));
function addSentence(b) {
  const last = b.rows[b.rows.length - 1];
  draft.value.splice(draft.value.indexOf(last) + 1, 0, { uid: ++uid, ...blank("S", "", b.label, b.order) });
}
function addPeriod() {
  const rows = sRows().filter((r) => !(r.text === EMPTY && !r.evidence_item_ids.length));
  setS(normalizePeriods([...rows, { uid: ++uid, ...blank("S", "", "", MAX_PERIOD_ORDER + 1) }]));
}
function delBlock(b) {
  const rows = sRows().filter((r) => !b.rows.includes(r));
  setS(rows.length ? normalizePeriods(rows) : [{ uid: ++uid, ...blank("S", EMPTY) }]);
}
const move = (b, delta) => setS(moveBlock(sRows(), b.order, delta));
const rename = (b, v) => setLabel(sRows(), b.order, v);
const vFit = { mounted: fit, updated: fit };
function fit(el) { el.style.height = "auto"; el.style.height = el.scrollHeight + "px"; }
function goSource(r) {
  const first = r.evidence_item_ids.find((x) => items.value.some((i) => i.id === x));
  if (first) { selectedItem.value = first; tab.value = "info"; }
}
async function copySoap() {
  const body = (s) => (s === "S" ? subjectiveText(sRows().filter(real)) : draft.value.filter((r) => r.section === s && real(r)).map((r) => "- " + r.text.trim()).join("\n"));
  const t = SECTIONS.map(([s, n]) => `${n.toUpperCase()}\n` + body(s)).join("\n\n");
  try { await navigator.clipboard.writeText(t); copied.value = true; setTimeout(() => (copied.value = false), 1800); } catch { actErr.value = "Tidak bisa menyalin ke papan klip."; }
}

// ---------- sumber di transkrip
const selected = computed(() => items.value.find((i) => i.id === selectedItem.value) || null);
const hl = computed(() => new Set(selected.value ? selected.value.segment_idxs : []));
const srcBox = ref(null);
watch(selected, async (s) => {
  if (!s) return;
  await nextTick();
  const el = srcBox.value && srcBox.value.querySelector(".hlrow");
  if (el) srcBox.value.scrollTo({ top: Math.max(0, el.offsetTop - 60), behavior: "smooth" });
});
function pick(i) { selectedItem.value = i; }
const missedAt = (m) => { const s = segs.value.find((x) => x.start_ms <= m.start_ms && m.start_ms <= x.end_ms); if (s) { selectedItem.value = null; tab.value = "transkrip"; nextTick(() => document.getElementById("seg" + s.idx)?.scrollIntoView({ block: "center" })); } };

// ---------- setujui & kirim
async function finalize() {
  confirm.value = false; actErr.value = ""; busy.value = true;
  try {
    if (status.value !== "approved") {
      const d = await save(true);
      await api(`/sessions/${id()}/approve`, { method: "POST", json: { soap_id: d.id, acknowledge_flagged: ack.value } });
      review.value.session.status = "approved";
      notifyParent("approved", id(), "approved");
    }
    await api(`/sessions/${id()}/submit`, { method: "POST" });
    await load();
    notifyParent("submitted", id(), "submitted");
    emit("reload");
  } catch (e) {
    actErr.value = errText(e);
    try { review.value.session.status = (await api(`/sessions/${id()}`)).status; } catch { /* abaikan */ }
  } finally { busy.value = false; }
}
const canSend = computed(() => ack.value && !busy.value && !!draft.value.some(real));
</script>

<template>
  <div v-if="loadErr" class="banner bad" role="alert">{{ loadErr }}</div>
  <div v-else-if="!review" class="load"><span class="spinner" /></div>
  <SubmittedPanel v-else-if="status === 'submitted' && tab === 'done'" :session="session" :review="review" @next="emit('next')" @back="tab = 'soap'" />
  <div v-else class="res">
    <div v-for="n in review.notices" :key="n" class="banner" :class="{ bad: n === 'kualitas_draft_rendah' }">{{ NOTICE[n] || n }}</div>

    <section class="card top">
      <header class="hd">
        <span class="avatar lg">{{ initials(patient?.name || session.no_rawat) }}</span>
        <div class="who">
          <div class="nm">{{ patient?.name || "No. rawat " + session.no_rawat }}</div>
          <div class="caption">
            <template v-if="patient">RM {{ patient.rm }} · {{ sexAge(patient) }} · </template>Durasi rekaman {{ dur(session.started_at && session.finished_at ? Math.round((new Date(session.finished_at) - new Date(session.started_at)) / 1000) : null) }}
            <template v-if="session.started_at"> · {{ clockHM(session.started_at) }}<template v-if="session.finished_at">–{{ clockHM(session.finished_at) }}</template></template>
          </div>
        </div>
        <span class="pill" :class="(STATUS_PILL[status] || [''])[0]">{{ (STATUS_PILL[status] || [0, status])[1] }}</span>
        <button v-if="status === 'submitted'" class="btn btn-sm" @click="tab = 'done'">Ringkasan pengiriman</button>
      </header>

      <nav class="tabs" role="tablist">
        <button role="tab" :aria-selected="tab === 'transkrip'" :class="{ on: tab === 'transkrip' }" @click="tab = 'transkrip'">Transkrip</button>
        <button role="tab" :aria-selected="tab === 'info'" :class="{ on: tab === 'info' }" @click="tab = 'info'">Info Klinis <span class="n">{{ items.length }}</span></button>
        <button role="tab" :aria-selected="tab === 'soap'" :class="{ on: tab === 'soap' }" @click="tab = 'soap'">SOAP</button>
        <button role="tab" :aria-selected="tab === 'kode'" :class="{ on: tab === 'kode' }" @click="tab = 'kode'">Kode Terminologi <span class="n">{{ codes.length }}</span></button>
        <button role="tab" :aria-selected="tab === 'jejak'" :class="{ on: tab === 'jejak' }" @click="tab = 'jejak'; loadTrail()">Jejak Sesi</button>
      </nav>

      <!-- Transkrip -->
      <div v-if="tab === 'transkrip'" class="pane tr">
        <div class="trl">
          <TranscriptSummary v-if="segs.length" :text="review.transcript.summary || ''" :status="review.transcript.summary_status || 'nonaktif'" />
          <ChatBubble v-for="s in segs" :id="'seg' + s.idx" :key="s.idx" :speaker="s.speaker" :time="mmss(s.start_ms)" :text="s.text" :highlight="hl.has(s.idx)" />
          <div v-if="!segs.length" class="banner bad">{{ review.job_errors?.stt && review.job_errors.stt !== "None" ? `Pengenalan suara gagal (kode: ${review.job_errors.stt}). Periksa layanan STT.` : review.transcript.is_empty ? "Tidak ada ucapan terdeteksi pada rekaman." : "Transkrip tidak tersedia (mungkin sudah dihapus sesuai retensi)." }}</div>
        </div>
        <aside v-if="review.missed.length" class="missed">
          <h3 class="h2">Terlewat</h3><p class="caption">Istilah klinis yang terdengar tetapi tidak terekstrak.</p>
          <button v-for="(m, i) in review.missed" :key="i" class="mi" @click="missedAt(m)"><b>[{{ m.kind }}]</b> {{ m.mention }} <span class="caption">@ {{ mmss(m.start_ms) }}</span></button>
        </aside>
      </div>

      <!-- Info Klinis -->
      <div v-else-if="tab === 'info'" class="pane two">
        <ClinicalItems :items="items" :selected="selectedItem" @select="pick" />
        <aside class="src card">
          <header class="sh"><Link2 :size="16" class="lk" /><h3 class="h2">Sumber di transkrip</h3><span class="caption sp">{{ selected ? FIELD[selected.field]?.label : "" }}</span></header>
          <div ref="srcBox" class="sb">
            <ChatBubble v-for="s in segs" :key="s.idx" :class="{ hlrow: hl.has(s.idx) }" :speaker="s.speaker" :time="mmss(s.start_ms)" :text="s.text" :highlight="hl.has(s.idx)" :marks="hl.has(s.idx) && selected ? [selected.evidence] : []" />
          </div>
          <footer class="sf">Klik item di kiri untuk melihat kalimat asalnya</footer>
        </aside>
      </div>

      <!-- SOAP -->
      <div v-else-if="tab === 'soap'" class="pane two soap">
        <div class="se">
          <section v-for="[sec, name, tone] in SECTIONS" :key="sec" class="sec">
            <header class="sh2">
              <span class="bd" :class="tone">{{ sec }}</span><h3 class="h2">{{ name }}</h3>
              <button v-if="sec === 'S' && !readOnly" class="btn btn-sm sw" :aria-pressed="sEdit" data-testid="s-edit" @click="sEdit = !sEdit"><Pencil :size="14" />{{ sEdit ? "Selesai mengedit" : "Edit per kalimat" }}</button>
            </header>
            <!-- Subjektif, mode baca: judul periode lalu paragraf naratif -->
            <div v-if="sec === 'S' && (readOnly || !sEdit)" class="rows per">
              <div v-for="b in sBlocks" :key="b.order" class="blk">
                <h4 v-if="b.label" class="pl">{{ b.label }}</h4>
                <p class="para">
                  <template v-for="r in b.rows" :key="r.uid">
                    <span class="snt" :class="{ flg: r.flagged, sus: r.is_ai_suspicion, empty: !real(r) }" :title="r.flagged ? 'Perlu dicek' : r.is_ai_suspicion ? 'Dugaan' : undefined"><template v-for="(p, k) in markerParts(r.text)" :key="k"><b v-if="p.mark === 'plus'" class="mk-plus">{{ p.text }}</b><span v-else-if="p.mark === 'minus'" class="mk-minus">{{ p.text }}</span><template v-else>{{ p.text }}</template></template></span>
                    <button v-if="r.evidence_item_ids.length" class="src-i" title="Lihat sumber di transkrip" aria-label="Lihat sumber" @click="goSource(r)"><Link2 :size="13" /></button>{{ " " }}
                  </template>
                </p>
                <span v-if="b.rows.some((r) => r.flagged)" class="pill pill-warning nodot">Ada kalimat perlu dicek</span>
              </div>
            </div>
            <!-- Subjektif, mode edit: judul periode bisa diubah, diurutkan, dihapus; kalimat tetap satu per baris -->
            <div v-else-if="sec === 'S'" class="per">
              <div v-for="(b, bi) in sBlocks" :key="b.order" class="blk ed">
                <div class="bh">
                  <input class="input pli" :value="b.label" maxlength="80" placeholder="Judul periode, mis. 3 Hari Sebelum Masuk Rumah Sakit" aria-label="Judul periode" @input="rename(b, $event.target.value)" />
                  <button class="bb" :disabled="bi === 0" title="Naikkan periode" aria-label="Naikkan periode" @click="move(b, -1)"><ChevronUp :size="15" /></button>
                  <button class="bb" :disabled="bi === sBlocks.length - 1" title="Turunkan periode" aria-label="Turunkan periode" @click="move(b, 1)"><ChevronDown :size="15" /></button>
                  <button class="bb" title="Hapus periode beserta kalimatnya" aria-label="Hapus periode" @click="delBlock(b)"><Trash2 :size="15" /></button>
                </div>
                <div class="rows">
                  <div v-for="r in b.rows" :key="r.uid" class="row" :class="{ flg: r.flagged, sus: r.is_ai_suspicion, empty: r.text === EMPTY }">
                    <textarea v-model="r.text" v-fit rows="1" :aria-label="`${name}, ${b.label || 'tanpa judul periode'}`" placeholder="Tulis kalimat subjektif…" />
                    <span v-if="r.flagged" class="pill pill-warning nodot">Perlu dicek</span>
                    <span v-if="r.is_ai_suspicion" class="pill pill-purple nodot">Dugaan</span>
                    <button v-if="r.evidence_item_ids.length" class="ib" title="Lihat sumber di transkrip" aria-label="Lihat sumber" @click="goSource(r)"><Link2 :size="15" /></button>
                    <button class="ib" title="Hapus kalimat" aria-label="Hapus kalimat" @click="delRow(r)"><X :size="15" /></button>
                  </div>
                </div>
                <button class="add" @click="addSentence(b)"><Plus :size="14" />Tambah kalimat</button>
              </div>
              <button class="add" :disabled="sBlocks.length > MAX_PERIOD_ORDER" data-testid="add-period" @click="addPeriod"><Plus :size="14" />Tambah periode</button>
            </div>
            <div v-else class="rows">
              <template v-for="r in draft.filter((x) => x.section === sec)" :key="r.uid">
                <div class="row" :class="{ flg: r.flagged, sus: r.is_ai_suspicion, empty: r.text === EMPTY }">
                  <textarea v-model="r.text" v-fit rows="1" :readonly="readOnly" :aria-label="`${name}`" :placeholder="'Tulis ' + name.toLowerCase() + '…'" />
                  <span v-if="r.flagged" class="pill pill-warning nodot">Perlu dicek</span>
                  <span v-if="r.is_ai_suspicion" class="pill pill-purple nodot">Dugaan</span>
                  <button v-if="r.evidence_item_ids.length" class="ib" title="Lihat sumber di transkrip" aria-label="Lihat sumber" @click="goSource(r)"><Link2 :size="15" /></button>
                  <button v-if="!readOnly" class="ib" title="Hapus kalimat" aria-label="Hapus kalimat" @click="delRow(r)"><X :size="15" /></button>
                </div>
              </template>
            </div>
            <button v-if="!readOnly && sec !== 'S'" class="add" @click="addRow(sec)"><Plus :size="14" />Tambah kalimat</button>
          </section>
          <footer class="sfoot">
            <span class="saved caption" :class="{ bad: saveErr }">{{ saveErr || (readOnly ? "Disetujui; tidak dapat diedit." : dirty ? "Menyimpan…" : savedAt ? "Disimpan otomatis " + clockHM(savedAt) : "Draft AI belum diedit") }}</span>
            <button class="btn btn-sm" @click="copySoap"><Copy :size="14" />{{ copied ? "Tersalin" : "Salin" }}</button>
          </footer>
        </div>
        <CodesPanel :session-id="session.id" :codes="codes" :items="items" :read-only="readOnly" @error="(m) => (actErr = m)">
          <template #footer>
            <div class="ap">
              <p v-if="flagged" class="banner" style="padding: 8px 10px">{{ flagged }} kalimat bertanda "Perlu dicek". Periksa sebelum menyetujui.</p>
              <label class="check"><input v-model="ack" type="checkbox" :disabled="status === 'submitted'" /><span>Saya telah meninjau SOAP dan kode di atas</span></label>
              <p v-if="actErr" class="banner bad" role="alert" style="padding: 8px 10px">{{ actErr }}</p>
              <button class="btn btn-navy btn-lg btn-block" :disabled="!mayFinalize || !canSend || status === 'submitted'" :title="mayFinalize ? '' : 'Peran Anda tidak boleh menyetujui atau mengirim SOAP'" data-testid="approve" @click="confirm = true">
                <ShieldCheck :size="18" />{{ busy ? "Memproses…" : status === "approved" ? "Kirim ulang ke SIMRS" : "Setujui & Kirim ke SIMRS" }}
              </button>
            </div>
          </template>
        </CodesPanel>
      </div>

      <!-- Jejak sesi -->
      <div v-else-if="tab === 'jejak'" class="pane trail">
        <p class="caption" style="margin-bottom: 12px">Catatan audit sesi ini: siapa melakukan apa dan kapan. Isi percakapan dan SOAP tidak pernah dicatat di sini.</p>
        <p v-if="trailErr" class="banner bad" role="alert">{{ trailErr }}</p>
        <ol v-else-if="trail" class="tl">
          <li v-for="(t, i) in trail" :key="i"><span class="tl-t">{{ clockHM(t.at) }}</span><span class="tl-a">{{ TRAIL[t.action] || t.action }}</span><span class="caption">{{ WHO[t.actor_type] || t.actor_type }}</span></li>
          <li v-if="!trail.length" class="caption">Belum ada catatan.</li>
        </ol>
        <p v-else class="caption">Memuat…</p>
      </div>

      <!-- Kode -->
      <div v-else class="pane two soap">
        <div class="se">
          <h3 class="h2">Butir yang dikodekan</h3>
          <p class="caption" style="margin-bottom: 12px">Klik butir untuk membuka kutipan asli di tab Info Klinis.</p>
          <ClinicalItems :items="coded" :selected="selectedItem" @select="(i) => { pick(i); tab = 'info'; }" />
        </div>
        <CodesPanel :session-id="session.id" :codes="codes" :items="items" :read-only="readOnly" @error="(m) => (actErr = m)">
          <template #footer>
            <div class="ap">
              <label class="check"><input v-model="ack" type="checkbox" :disabled="status === 'submitted'" /><span>Saya telah meninjau SOAP dan kode di atas</span></label>
              <p v-if="actErr" class="banner bad" role="alert" style="padding: 8px 10px">{{ actErr }}</p>
              <button class="btn btn-navy btn-lg btn-block" :disabled="!mayFinalize || !canSend || status === 'submitted'" :title="mayFinalize ? '' : 'Peran Anda tidak boleh menyetujui atau mengirim SOAP'" @click="confirm = true"><ShieldCheck :size="18" />{{ status === "approved" ? "Kirim ulang ke SIMRS" : "Setujui & Kirim ke SIMRS" }}</button>
            </div>
          </template>
        </CodesPanel>
      </div>

      <footer v-if="tab === 'info'" class="foot">
        <span class="caption ft"><Sparkles :size="15" class="sp2" />{{ items.length }} informasi klinis terdeteksi · ditinjau sebelum disusun jadi SOAP</span>
        <button class="btn btn-primary" @click="tab = 'soap'">Lanjut ke SOAP</button>
      </footer>
    </section>

    <Modal v-if="confirm" :width="440" label="Setujui dan kirim" @close="confirm = false">
      <h2 class="h1">Setujui &amp; kirim ke SIMRS?</h2>
      <p class="muted" style="margin: 10px 0 20px">Setelah disetujui, SOAP dan kode tidak dapat diedit. Dokter bertanggung jawab atas isi catatan.</p>
      <div class="cf"><button class="btn" @click="confirm = false">Batal</button><button class="btn btn-navy" data-testid="approve-confirm" @click="finalize">Setujui &amp; Kirim</button></div>
    </Modal>
  </div>
</template>

<style scoped>
.load { display: grid; place-items: center; padding: 60px; }
.res { display: grid; gap: 14px; max-width: 1400px; margin: 0 auto; }
.top { overflow: hidden; }
.hd { display: flex; align-items: center; gap: 14px; padding: 16px 20px; flex-wrap: wrap; } .who { flex: 1; min-width: 0; } .nm { font-weight: 700; font-size: 16px; }
.trail { padding: 20px; }
.tl { list-style: none; margin: 0; padding: 0; display: grid; gap: 2px; }
.tl li { display: grid; grid-template-columns: 56px 1fr auto; gap: 12px; align-items: baseline; padding: 8px 0; border-bottom: 1px solid var(--border); }
.tl-t { font-variant-numeric: tabular-nums; color: var(--muted); font-size: 13px; }
.tl-a { font-weight: 600; }
.tabs { display: flex; gap: 8px; padding: 0 12px; border-top: 1px solid var(--border); border-bottom: 1px solid var(--border); overflow-x: auto; }
.tabs button { display: inline-flex; align-items: center; gap: 8px; height: 48px; padding: 0 16px; border: 0; background: none; color: var(--muted); font-weight: 500; border-bottom: 2px solid transparent; white-space: nowrap; margin-bottom: -1px; }
.tabs button.on { color: var(--purple-600); font-weight: 700; border-bottom-color: var(--purple-600); }
.n { display: inline-grid; place-items: center; min-width: 20px; height: 20px; padding: 0 6px; border-radius: 999px; background: var(--purple-100); color: var(--purple-600); font-size: 11px; font-weight: 700; }
.pane { padding: 20px; }
.two { display: grid; grid-template-columns: minmax(0, 1fr) minmax(320px, 420px); gap: 20px; align-items: start; }
.soap { grid-template-columns: minmax(0, 1fr) minmax(340px, 400px); }
.src { display: flex; flex-direction: column; max-height: 640px; min-height: 420px; overflow: hidden; }
.sh { display: flex; align-items: center; gap: 8px; padding: 14px 16px; border-bottom: 1px solid var(--border); } .lk { color: var(--purple-600); } .sp { margin-left: auto; }
.sb { flex: 1; overflow-y: auto; padding: 10px 8px; position: relative; } .sf { padding: 12px 16px; border-top: 1px solid var(--border); font-size: 12px; color: var(--subtle); }
.tr { display: grid; grid-template-columns: minmax(0, 1fr) 300px; gap: 20px; } .trl { max-width: 860px; }
.missed { align-self: start; border: 1px solid var(--border); border-radius: var(--radius-sm); padding: 14px; display: grid; gap: 6px; } .mi { text-align: left; border: 0; background: none; padding: 6px 8px; border-radius: 6px; } .mi:hover { background: var(--bg); }
.foot { display: flex; align-items: center; justify-content: space-between; gap: 12px; padding: 16px 20px; border-top: 1px solid var(--border); flex-wrap: wrap; } .ft { display: flex; align-items: center; gap: 8px; font-size: 13px; } .sp2 { color: var(--purple-600); }

.se { border: 1px solid var(--border); border-radius: var(--radius); background: var(--surface); }
.sec { padding: 16px 20px; border-bottom: 1px solid var(--border); } .sec:last-of-type { border-bottom: 0; }
.sh2 { display: flex; align-items: center; gap: 12px; margin-bottom: 8px; }
.bd { display: inline-grid; place-items: center; width: 32px; height: 32px; border-radius: 8px; font-weight: 700; } .bd.info { background: var(--info-bg); color: var(--info); } .bd.teal { background: var(--teal-bg); color: var(--teal); } .bd.warning { background: var(--warning-bg); color: var(--warning); } .bd.purple { background: var(--purple-100); color: var(--purple-600); }
.rows { display: grid; gap: 4px; padding-left: 44px; }
.row { display: flex; align-items: flex-start; gap: 6px; padding: 2px 6px; border-radius: 8px; border: 1px solid transparent; } .row:hover, .row:focus-within { border-color: var(--border); }
.row.flg { background: var(--warning-bg); border-color: color-mix(in srgb, var(--warning) 35%, transparent); } .row.sus { background: var(--purple-50); }
.row textarea { flex: 1; min-width: 0; border: 0; outline: 0; resize: none; background: transparent; line-height: 1.6; padding: 4px 0; overflow: hidden; } .row.empty textarea { color: var(--subtle); font-style: italic; }
.row .pill { margin-top: 5px; } .ib { flex: none; width: 28px; height: 28px; margin-top: 2px; border: 0; background: none; color: var(--subtle); border-radius: 6px; display: grid; place-items: center; opacity: 0; } .row:hover .ib, .row:focus-within .ib { opacity: 1; } .ib:hover { background: var(--bg); color: var(--ink); }
.add { margin: 6px 0 0 44px; display: inline-flex; align-items: center; gap: 4px; border: 0; background: none; color: var(--purple-600); font-size: 13px; font-weight: 600; padding: 4px 6px; border-radius: 6px; } .add:hover { background: var(--purple-50); }
.sw { margin-left: auto; }
.per { display: grid; gap: 12px; padding-left: 44px; } .rows.per { gap: 12px; }
.blk { display: grid; gap: 4px; } .blk.ed { padding: 10px 12px; border: 1px solid var(--border); border-radius: var(--radius-sm); }
.pl { margin: 0; font-size: 14px; font-weight: 700; color: var(--heading); }
.para { margin: 0; line-height: 1.7; }
.snt.flg { background: var(--warning-bg); text-decoration: underline dotted var(--warning); text-underline-offset: 3px; } .snt.sus { background: var(--purple-50); } .snt.empty { color: var(--subtle); font-style: italic; }
.mk-plus { font-weight: 700; } .mk-minus { color: var(--muted); }
.src-i { display: inline-grid; place-items: center; width: 22px; height: 22px; vertical-align: middle; border: 0; background: none; color: var(--subtle); border-radius: 6px; } .src-i:hover { background: var(--bg); color: var(--purple-600); }
.bh { display: flex; align-items: center; gap: 4px; } .pli { flex: 1; min-width: 0; font-weight: 700; }
.bb { flex: none; width: 30px; height: 30px; border: 0; background: none; color: var(--muted); border-radius: 6px; display: grid; place-items: center; } .bb:hover:not(:disabled) { background: var(--bg); color: var(--ink); } .bb:disabled { opacity: .35; }
.per .rows { padding-left: 0; } .per .add { margin-left: 0; justify-self: start; } .add:disabled { opacity: .5; }
.sfoot { display: flex; align-items: center; justify-content: space-between; padding: 12px 20px; border-top: 1px solid var(--border); } .saved.bad { color: var(--danger); }
.ap { display: grid; gap: 10px; padding: 14px 16px 16px; border-top: 1px solid var(--border); }
.cf { display: flex; justify-content: flex-end; gap: 10px; }
@media (max-width: 1100px) { .two, .soap, .tr { grid-template-columns: 1fr; } .src { max-height: 420px; } .rows, .per { padding-left: 0; } .add { margin-left: 0; } }
</style>
