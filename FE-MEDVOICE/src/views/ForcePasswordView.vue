<script setup>
// Halaman wajib ganti kata sandi: pengguna yang kata sandinya dipasang admin (akun baru, reset, lupa kata sandi)
// tertahan di sini sampai menggantinya. Server menolak semua fitur lain (403 AUTH_PASSWORD_CHANGE_REQUIRED).
import { computed, ref } from "vue";
import { useRouter } from "vue-router";
import { Eye, EyeOff, Lock, LogOut, ShieldCheck } from "lucide-vue-next";
import { ApiError, api, auth, errText, logout, signOut } from "../api.js";
import Logo from "../components/Logo.vue";

const router = useRouter();
const cur = ref(""), next = ref(""), again = ref(""), show = ref(false), busy = ref(false), err = ref("");

const tooShort = computed(() => next.value.length > 0 && next.value.length < 10);
const same = computed(() => next.value.length > 0 && next.value === cur.value);
const mismatch = computed(() => again.value.length > 0 && next.value !== again.value);
const canSave = computed(() => cur.value && next.value.length >= 10 && !same.value && next.value === again.value && !busy.value);

async function save() {
  err.value = ""; busy.value = true;
  try {
    await api("/me/password", { method: "POST", json: { current_password: cur.value, new_password: next.value } });
    // Semua sesi lama dimatikan server: masuk lagi dengan kata sandi baru.
    logout(); router.replace({ path: "/login", query: { changed: "1" } });
  } catch (e) { err.value = e instanceof ApiError ? errText(e) : "Tidak dapat terhubung ke server."; } finally { busy.value = false; }
}
async function out() { await signOut(); router.replace("/login"); }
</script>

<template>
  <main class="force">
    <form class="card box" @submit.prevent="save">
      <div class="lg"><Logo :size="1.1" /></div>
      <h1 class="h1"><ShieldCheck :size="22" />Buat kata sandi baru</h1>
      <p class="muted">Halo <b>{{ auth.me?.display_name }}</b>. Akun Anda masih memakai kata sandi sementara dari admin. Ganti dulu dengan kata sandi yang hanya Anda ketahui sebelum memakai MedVoice.</p>

      <div class="field"><label for="f0">Kata sandi sementara</label>
        <input id="f0" v-model="cur" class="input" :type="show ? 'text' : 'password'" autocomplete="current-password" required /></div>
      <div class="field"><label for="f1">Kata sandi baru</label>
        <input id="f1" v-model="next" class="input" :type="show ? 'text' : 'password'" autocomplete="new-password" required />
        <span v-if="tooShort" class="hint bad">Minimal 10 karakter.</span>
        <span v-else-if="same" class="hint bad">Harus berbeda dari kata sandi sementara.</span>
        <span v-else class="hint">Minimal 10 karakter.</span></div>
      <div class="field"><label for="f2">Ulangi kata sandi baru</label>
        <input id="f2" v-model="again" class="input" :type="show ? 'text' : 'password'" autocomplete="new-password" required />
        <span v-if="mismatch" class="hint bad">Tidak sama dengan kata sandi baru.</span></div>

      <p v-if="err" class="banner bad" role="alert">{{ err }}</p>
      <p class="banner info">Setelah tersimpan, Anda diminta masuk lagi dengan kata sandi baru.</p>
      <div class="row">
        <button type="button" class="btn btn-sm" @click="show = !show"><component :is="show ? EyeOff : Eye" :size="16" />{{ show ? "Sembunyikan" : "Tampilkan" }}</button>
        <button class="btn btn-primary grow" :disabled="!canSave"><Lock :size="16" />{{ busy ? "Menyimpan…" : "Simpan kata sandi" }}</button>
      </div>
      <button type="button" class="link" @click="out"><LogOut :size="14" />Keluar</button>
    </form>
  </main>
</template>

<style scoped>
.force { min-height: 100%; display: grid; place-items: center; padding: 24px; background: var(--bg); }
.box { width: 100%; max-width: 460px; padding: 32px; display: grid; gap: 16px; }
.lg { display: grid; place-items: center; }
.h1 { font-size: 22px; display: flex; align-items: center; gap: 10px; }
.h1 svg { color: var(--purple-600); flex: none; }
.hint { font-size: 12px; color: var(--muted); }
.hint.bad { color: var(--danger); }
.row { display: flex; gap: 10px; align-items: center; }
.grow { flex: 1; justify-content: center; }
.link { display: inline-flex; align-items: center; justify-content: center; gap: 6px; border: 0; background: none; color: var(--muted); font-size: 13px; font-weight: 600; cursor: pointer; }
.link:hover { color: var(--text, inherit); }
</style>
