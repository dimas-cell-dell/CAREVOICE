# MedVoice Frontend

Antarmuka web MedVoice (Vue 3 + Vite). UI dilayani di path `/ui/`, dan semua request `/v1` diteruskan ke engine API (backend) lewat proxy sehingga browser hanya melihat satu origin.

## Prasyarat

- Node.js 22 atau lebih baru (untuk mode development)
- Docker dan Docker Compose (untuk mode deploy)
- Backend Go MedVoice (`../medvoice-server`) sudah berjalan, default di `http://localhost:8090`

## 1. Konfigurasi `.env`

Salin file contoh, lalu sesuaikan nilainya:

```powershell
copy .env.example .env
```

| Variabel | Dipakai oleh | Keterangan |
|---|---|---|
| `API_UPSTREAM` | Docker (nginx) | Alamat backend Go. `http://app:8080` bila backend jalan di Docker di host yang sama (container ikut network-nya); server lain: `http://IP:8090` |
| `FRAME_ANCESTORS` | Docker (nginx) | Origin web RS yang boleh menyematkan widget, dipisah spasi. Kosong = hanya origin sendiri |
| `WEB_PORT` | Docker | Port UI di host (hanya 127.0.0.1), default `8080` |
| `DEV_PORT` | `make dev` | Port Vite dev server, default `5173` |
| `DEV_API_UPSTREAM` | `make dev` | Alamat backend Go yang diproksi di `/v1`, default `http://localhost:8090` |

Tidak ada variabel yang masuk ke bundel JS. File `.env` tidak ikut di-commit.

## 2. Perintah (make)

Semua perintah lewat `make`, sama seperti repo lain. `make help` menampilkan daftar lengkap.

```powershell
make serve      # tanpa Docker: npm ci + Vite hot reload  -> http://localhost:5173/ui/
make dev        # sama, tanpa npm ci (dependensi sudah terpasang)
make up         # build produksi + nginx di container      -> http://localhost:8080/ui/
make down       # hentikan container
make logs       # ikuti log nginx
make build      # build produksi ke dist/
make preview    # pratinjau hasil build di host
make test       # unit test (src/live/*.test.js)
```

Port `DEV_PORT`/`WEB_PORT` dan target proxy `DEV_API_UPSTREAM`/`API_UPSTREAM` dibaca dari `.env`.
Backend Go harus sudah aktif karena semua request `/v1` diproksi ke sana.

## 3. Menjalankan dengan Docker (deploy)

Dari folder ini:

```powershell
make up
```

Container nginx akan:

- melayani UI di `http://localhost:8080/ui/` (sesuai `WEB_PORT`)
- mem-proxy `/v1` (HTTP dan WebSocket) ke `API_UPSTREAM`
- mengarahkan `/` ke `/ui/`

Port hanya dibuka di `127.0.0.1`. Untuk akses dari luar, letakkan di belakang reverse proxy dengan TLS.

Perintah berguna: `make logs` (log), `make down` (hentikan), `make up` (rebuild setelah ada perubahan kode).

Jika backend berada di server lain, isi `API_UPSTREAM` dengan alamatnya, mis. `http://10.0.0.5:8090`.

## Umpan balik dan gangguan koneksi

Ditangani terpusat, jadi halaman baru otomatis mendapatkannya:

- `src/api.js`: semua panggilan API. Batas waktu 30 detik (kecuali unggah berkas), coba ulang otomatis hanya untuk `GET`,
  dan `errText(e)` mengubah error apa pun menjadi pesan untuk pengguna (jaringan, timeout, 429, 5xx + kode laporan).
- `src/net.js`: keadaan koneksi (`net`), `toast()` / `toast.ok()` / `toast.err()`, dan `noticeRef()` untuk pesan sukses.
- `src/components/Feedback.vue` (dipasang sekali di `App.vue`): garis memuat, pita "server tidak dapat dihubungi", toast.
- `App.vue`: layar tunggu bila profil belum bisa dimuat, dan lanjut otomatis saat server kembali.

Aturan untuk halaman baru: panggil API lewat `api()`, tampilkan gagal dengan `errText(e)`, dan sukses dengan `toast.ok()`.
Jangan memanggil `fetch` langsung dan jangan menelan error dengan `catch {}` kecuali memang tidak perlu diberitahukan.

CI (`.github/workflows/ci.yml`) menjalankan `npm ci`, `npm test`, `npm run build`, build image, dan memastikan nginx
menyala walau backend belum ada.

## Struktur folder

```
src/
  assets/      aset statis (ikon, gambar)
  components/  komponen Vue yang dipakai ulang
  live/        logika transkrip langsung (WebSocket, audio) beserta unit test
  styles/      stylesheet global
  views/       halaman aplikasi (termasuk views/admin)
public/        file statis yang disalin apa adanya ke dist/
nginx.conf.template  konfigurasi nginx untuk container
```

## Troubleshooting

- **UI tampil tapi API gagal**: pastikan backend berjalan dan `DEV_API_UPSTREAM` atau `API_UPSTREAM` menunjuk ke alamat yang benar.
- **Port bentrok**: ubah `DEV_PORT` atau `WEB_PORT` di `.env`, lalu `make dev` / `make up` lagi.
- **Docker di Linux tidak bisa mencapai backend di host**: `docker-compose.yml` sudah memetakan `host.docker.internal` ke host-gateway. Pastikan backend mendengarkan di `0.0.0.0`, bukan hanya `127.0.0.1`.
- **Widget tidak bisa di-embed di web RS**: tambahkan origin web RS ke `FRAME_ANCESTORS`, lalu rebuild container.

## Halaman dan hak akses

Menu dan tombol mengikuti **izin** pengguna (`permissions` dari `GET /v1/me`), bukan nama perannya; server tetap menolak
(403) apa pun di luar izin. Fungsi `can("soap:approve")` dan daftar `adminPages()` ada di `src/api.js`.

| Halaman | Alamat | Izin |
|---|---|---|
| Antrean Pasien | `#/queue` | `queue:view` (mulai sesi: `session:record`) |
| Sesi & Riwayat | `#/session/:id`, `#/history` | `session:read` (edit: `soap:edit`; setujui & kirim: `soap:approve` + `soap:submit`) |
| Pengguna (+ permintaan atur ulang kata sandi, buka kunci) | `#/admin/pengguna` | `user:manage`; pengelola platform: `hospital:manage` |
| Peran & Izin | `#/admin/peran` | `role:manage` |
| Antrean & Unit | `#/admin/antrean` | `visit:manage` |
| Integrasi SIMRS | `#/admin/integrasi` | `integration:manage` |
| Pengaturan (+ log audit) | `#/admin/pengaturan` | `settings:manage` (tab audit: `audit:read`) |
| Log Audit | `#/admin/audit` | `audit:read` tanpa `settings:manage` |
| Status Sistem | `#/admin/sistem` | `system:read` |
| Profil Saya | `#/profil` | semua pengguna |

Alur akun: kata sandi sementara dari admin memaksa pengguna ke `#/ganti-sandi` sampai diganti; setelah ganti kata sandi
pengguna masuk lagi; "Lupa kata sandi?" di halaman login mengirim permintaan ke admin RS (tanpa tautan/token); tombol
keluar mencabut token di server.
