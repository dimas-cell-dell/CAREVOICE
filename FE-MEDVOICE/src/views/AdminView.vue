<script setup>
// Bagian admin. Halaman yang tampil mengikuti IZIN pengguna (adminPages di api.js), bukan nama role-nya: setiap menu
// punya izinnya sendiri. Superadmin bekerja di rumah sakit yang ia pilih di sidebar dan memegang semua izin di sana,
// jadi semua menu tampil; role buatan RS melihat halaman sesuai izinnya. Profil sendiri ada di menu "Profil Saya".
import { computed } from "vue";
import { useRoute } from "vue-router";
import { adminPages, auth, isSuperadmin } from "../api.js";
import { app } from "../store.js";
import AppShell from "../components/AppShell.vue";
import AdminHospitals from "./admin/AdminHospitals.vue";
import AdminIntegration from "./admin/AdminIntegration.vue";
import AdminRoles from "./admin/AdminRoles.vue";
import AdminSettings from "./admin/AdminSettings.vue";
import AdminUsers from "./admin/AdminUsers.vue";
import AdminVisits from "./admin/AdminVisits.vue";
import AuditLog from "./admin/AuditLog.vue";
import SystemStatus from "./admin/SystemStatus.vue";

const route = useRoute();
// Alamat halaman yang bukan haknya jatuh ke halaman admin pertama miliknya; server juga menolak datanya.
const pages = computed(() => adminPages());
const page = computed(() => (pages.value.find((x) => x.page === route.params.page) || pages.value[0] || { page: "" }).page);
const title = computed(() => pages.value.find((x) => x.page === page.value)?.label || "Admin");
// Berpindah rumah sakit = halaman dirender ulang supaya memuat data rumah sakit yang baru.
const key = computed(() => page.value + ":" + app.hospitalRev);
</script>

<template>
  <AppShell :title="title" :crumb="auth.me?.acting_hospital || (isSuperadmin() ? 'Platform' : 'Admin RS')" :search="false">
    <AdminUsers v-if="page === 'pengguna'" :key="key" />
    <AdminRoles v-else-if="page === 'peran'" :key="key" />
    <AdminVisits v-else-if="page === 'antrean'" :key="key" />
    <AdminIntegration v-else-if="page === 'integrasi'" :key="key" />
    <AdminSettings v-else-if="page === 'pengaturan'" :key="key" />
    <div v-else-if="page === 'audit'" :key="key" class="adm-wrap adm-wide"><AuditLog /></div>
    <AdminHospitals v-else-if="page === 'rumah-sakit'" />
    <SystemStatus v-else-if="page === 'sistem'" />
  </AppShell>
</template>
