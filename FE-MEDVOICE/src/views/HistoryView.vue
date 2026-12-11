<script setup>
import { computed, onMounted, ref, watch } from "vue";
import { useRoute, useRouter } from "vue-router";
import { CalendarDays, ChevronDown, Download, Eye, Filter, MoreHorizontal, RotateCcw, Search } from "lucide-vue-next";
import { api, errText } from "../api.js";
import { dateShort, dur, initials } from "../format.js";
import { isYmd, PRESETS, presetOf, rangeError, rangeLabel, ymd } from "../dates.js";
import { toast } from "../net.js";
import AppShell from "../components/AppShell.vue";

const route = useRoute(), router = useRouter();
const PAGE = 8;
// Ekspor CSV mengambil seluruh hasil terfilter dalam satu permintaan, dibatasi sama dengan batas server.
const EXPORT_MAX = 1000;
const STATUS = {
  submitted: ["pill-info", "Terkirim"], approved: ["pill-success", "Disetujui"], review: ["pill-warning", "Perlu review"], failed: ["pill-danger", "Gagal"],
  processing: ["pill-purple", "Diproses"], recording: ["pill-danger", "Merekam"], cancelled: ["", "Dibatalkan"],
};
// Filter dibaca dari URL saat dibuka (tautan, tombol back, muat ulang) dan ditulis kembali dengan replace.
const qs = (k) => (typeof route.query[k] === "string" ? route.query[k] : "");
const q = ref(qs("q")), status = ref(STATUS[qs("status")] ? qs("status") : ""), page = ref(1);
const dateFrom = ref(isYmd(qs("from")) ? qs("from") : ""), dateTo = ref(isYmd(qs("to")) ? qs("to") : "");
const data = ref(null), err = ref(""), loading = ref(false), menu = ref(null), exporting = ref(false);
// "Hari ini" menurut zona waktu RS dari server; tanggal browser hanya cadangan sebelum jawaban pertama.
const today = computed(() => data.value?.today || ymd());
const dateErr = computed(() => rangeError(dateFrom.value, dateTo.value));
const dateActive = computed(() => !!(dateFrom.value || dateTo.value));
const preset = computed(() => presetOf(dateFrom.value, dateTo.value, today.value));
const activeRange = computed(() => rangeLabel(dateFrom.value, dateTo.value));

function params(extra = {}) {
  const p = new URLSearchParams(extra);
  if (q.value.trim()) p.set("q", q.value.trim());
  if (status.value) p.set("status", status.value);
  if (dateFrom.value) p.set("from", dateFrom.value);
  if (dateTo.value) p.set("to", dateTo.value);
  return p;
}

function syncUrl() {
  const query = { ...route.query };
  for (const [k, v] of Object.entries({ q: q.value.trim(), status: status.value, from: dateFrom.value, to: dateTo.value })) {
    if (v) query[k] = v; else delete query[k];
  }
  router.replace({ query });
}

let timer, seq = 0;
async function load() {
  if (dateErr.value) return;                                  // rentang tidak sah: jangan kirim, pesan tampil di bilah filter
  const my = ++seq;
  loading.value = true; err.value = "";
  try {
    const out = await api("/sessions?" + params({ limit: PAGE, offset: (page.value - 1) * PAGE }));
    if (my === seq) data.value = out;
  } catch (e) { if (my === seq) err.value = errText(e); } finally { if (my === seq) loading.value = false; }
}
onMounted(load);
watch(page, load);
watch([status, dateFrom, dateTo], () => { syncUrl(); if (page.value !== 1) page.value = 1; else load(); });
watch(q, () => { clearTimeout(timer); timer = setTimeout(() => { syncUrl(); if (page.value !== 1) page.value = 1; else load(); }, 300); });
watch(() => route.query.q, (v) => { if (typeof v === "string" && v !== q.value.trim()) q.value = v; });

function applyPreset(p) { [dateFrom.value, dateTo.value] = p.range(today.value); }
function resetDates() { dateFrom.value = ""; dateTo.value = ""; }

const total = computed(() => data.value?.total || 0);
const pages = computed(() => Math.max(1, Math.ceil(total.value / PAGE)));
const first = computed(() => (total.value ? (page.value - 1) * PAGE + 1 : 0));
const last = computed(() => Math.min(total.value, page.value * PAGE));
const open = (s) => router.push(`/session/${s.id}`);

// Ekspor seluruh hasil terfilter (bukan hanya halaman yang tampil), sampai EXPORT_MAX baris.
async function csv() {
  exporting.value = true;
  try {
    const all = await api("/sessions?" + params({ limit: EXPORT_MAX, offset: 0 }));
    const rows = [["Waktu", "Pasien", "No. RM", "No. rawat", "Kode ICD-10", "Durasi", "Status"], ...all.items.map((s) => [
      dateShort(s.created_at), s.patient?.name || "", s.patient?.rm || "", s.no_rawat, s.icd10 || "", dur(s.duration_s), (STATUS[s.status] || [0, s.status])[1]])];
    const body = rows.map((r) => r.map((c) => '"' + String(c).replace(/"/g, '""') + '"').join(",")).join("\n");
    const suffix = dateActive.value ? `-${dateFrom.value || "awal"}_${dateTo.value || "kini"}` : "";
    const a = Object.assign(document.createElement("a"), { href: URL.createObjectURL(new Blob(["﻿" + body], { type: "text/csv" })), download: `riwayat-sesi${suffix}.csv` });
    a.click(); URL.revokeObjectURL(a.href);
    if (all.total > all.items.length) toast(`Diekspor ${all.items.length} dari ${all.total} sesi (batas ${EXPORT_MAX} baris). Persempit rentang tanggal untuk sisanya.`, "info");
  } catch (e) { err.value = errText(e); } finally { exporting.value = false; }
}
</script>

<template>
  <AppShell title="Riwayat Sesi" crumb="Dokumentasi" :search="false">
    <div class="bar">
      <label class="srch"><Search :size="16" /><input v-model="q" placeholder="Cari nama atau no. RM" aria-label="Cari" /></label>
      <label class="sel"><Filter :size="16" />
        <select v-model="status" aria-label="Status">
          <option value="">Status: Semua</option><option v-for="(v, k) in STATUS" :key="k" :value="k">{{ v[1] }}</option>
        </select><ChevronDown :size="14" />
      </label>
      <button class="btn sp" :disabled="!data?.items.length || exporting || !!dateErr" @click="csv"><Download :size="16" />{{ exporting ? "Mengekspor…" : "Ekspor CSV" }}</button>
    </div>
    <div class="dates" role="group" aria-label="Filter tanggal sesi">
      <label class="dt"><CalendarDays :size="16" /><span>Dari</span>
        <input v-model="dateFrom" type="date" aria-label="Dari tanggal" :max="dateTo || today" /></label>
      <label class="dt"><span>Sampai</span>
        <input v-model="dateTo" type="date" aria-label="Sampai tanggal" :min="dateFrom || undefined" :max="today" /></label>
      <div class="presets">
        <button v-for="p in PRESETS" :key="p.key" type="button" class="btn btn-sm chip" :class="{ on: preset === p.key }" :aria-pressed="preset === p.key" @click="applyPreset(p)">{{ p.label }}</button>
        <button v-if="dateActive" type="button" class="btn btn-sm" @click="resetDates"><RotateCcw :size="14" />Reset</button>
      </div>
    </div>
    <p v-if="dateErr" class="banner bad" role="alert">{{ dateErr }}</p>
    <p v-if="err" class="banner bad" role="alert">{{ err }}</p>

    <section class="card">
      <div class="scroll">
        <table>
          <thead><tr><th>WAKTU</th><th>PASIEN</th><th>KODE ICD-10</th><th>DURASI REKAM</th><th>STATUS</th><th /></tr></thead>
          <tbody>
            <tr v-for="s in data?.items || []" :key="s.id" class="r" tabindex="0" @click="open(s)" @keydown.enter="open(s)">
              <td class="tm">{{ dateShort(s.created_at) }}</td>
              <td><div class="pt"><span class="avatar">{{ initials(s.patient?.name || s.no_rawat) }}</span><div><div class="nm">{{ s.patient?.name || s.no_rawat }}</div><div v-if="s.patient" class="caption">RM {{ s.patient.rm }}</div></div></div></td>
              <td class="cd">{{ s.icd10 || "—" }}</td>
              <td class="tm">{{ dur(s.duration_s) }}</td>
              <td><span class="pill" :class="(STATUS[s.status] || [''])[0]">{{ (STATUS[s.status] || [0, s.status])[1] }}</span></td>
              <td class="mn" @click.stop>
                <button class="ib" aria-label="Aksi" @click="menu = menu === s.id ? null : s.id"><MoreHorizontal :size="18" /></button>
                <div v-if="menu === s.id" class="menu card"><button @click="open(s)"><Eye :size="14" />Buka sesi</button></div>
              </td>
            </tr>
            <tr v-if="data && !data.items.length"><td colspan="6" class="empty">
              <template v-if="loading">Memuat…</template>
              <template v-else-if="dateActive">Tidak ada sesi pada rentang tanggal ini.
                <button type="button" class="btn btn-sm rs" @click="resetDates"><RotateCcw :size="14" />Reset filter</button></template>
              <template v-else>Belum ada sesi yang cocok.</template>
            </td></tr>
          </tbody>
        </table>
      </div>
      <footer class="pg">
        <span class="caption">Menampilkan {{ first }}–{{ last }} dari {{ total }} sesi<template v-if="activeRange"> · {{ activeRange }}</template></span>
        <div class="pn">
          <button class="btn btn-sm" :disabled="page <= 1" @click="page--">Sebelumnya</button>
          <button v-for="n in Math.min(pages, 5)" :key="n" class="btn btn-sm num" :class="{ cur: n === page }" @click="page = n">{{ n }}</button>
          <button class="btn btn-sm" :disabled="page >= pages" @click="page++">Berikutnya</button>
        </div>
      </footer>
    </section>
  </AppShell>
</template>

<style scoped>
.bar { display: flex; gap: 12px; margin-bottom: 16px; flex-wrap: wrap; }
.srch, .sel { display: flex; align-items: center; gap: 8px; height: 40px; padding: 0 12px; border: 1px solid var(--border); border-radius: var(--radius-sm); background: var(--surface); color: var(--subtle); }
.srch { flex: 1; min-width: 220px; max-width: 320px; } .srch input { flex: 1; border: 0; outline: 0; background: none; color: var(--ink); min-width: 0; }
.sel select { appearance: none; border: 0; outline: 0; background: none; color: var(--ink); padding-right: 4px; cursor: pointer; } .sp { margin-left: auto; }
.srch:focus-within, .sel:focus-within, .dt:focus-within { border-color: var(--purple-600); box-shadow: 0 0 0 3px var(--purple-50); }
.dates { display: flex; gap: 12px; margin: -4px 0 16px; flex-wrap: wrap; align-items: center; }
.dt { display: flex; align-items: center; gap: 8px; height: 40px; padding: 0 12px; border: 1px solid var(--border); border-radius: var(--radius-sm); background: var(--surface); color: var(--subtle); font-size: 13px; }
.dt input { border: 0; outline: 0; background: none; color: var(--ink); font: inherit; color-scheme: light dark; }
.presets { display: flex; gap: 6px; flex-wrap: wrap; }
.chip.on { background: var(--purple-600); border-color: var(--purple-600); color: #fff; }
.rs { margin-left: 8px; vertical-align: middle; }
.scroll { overflow-x: auto; } table { width: 100%; border-collapse: collapse; min-width: 720px; }
th { text-align: left; font-size: 11px; font-weight: 600; letter-spacing: .06em; color: var(--subtle); padding: 14px 16px; border-bottom: 1px solid var(--border); }
td { padding: 10px 16px; border-bottom: 1px solid var(--border); height: 60px; } .r { cursor: pointer; } .r:hover td, .r:focus-visible td { background: var(--purple-50); }
.tm { color: var(--muted); font-variant-numeric: tabular-nums; } .cd { color: var(--purple-600); font-weight: 700; }
.pt { display: flex; align-items: center; gap: 12px; } .nm { font-weight: 600; line-height: 1.25; }
.mn { position: relative; width: 56px; } .ib { width: 32px; height: 32px; border: 0; background: none; border-radius: 6px; color: var(--muted); display: grid; place-items: center; } .ib:hover { background: var(--bg); }
.menu { position: absolute; right: 12px; top: 44px; z-index: 5; padding: 6px; box-shadow: var(--shadow-pop); } .menu button { display: flex; align-items: center; gap: 8px; border: 0; background: none; padding: 8px 12px; border-radius: 6px; white-space: nowrap; } .menu button:hover { background: var(--bg); }
.empty { text-align: center; color: var(--muted); padding: 40px; }
.pg { display: flex; align-items: center; justify-content: space-between; padding: 14px 16px; gap: 12px; flex-wrap: wrap; } .pn { display: flex; gap: 6px; }
.num.cur { background: var(--purple-600); border-color: var(--purple-600); color: #fff; }
</style>
