# Progres MedVoice

## Fase 0 — Orientasi dan lingkungan

Lulus untuk baseline pada 18 November 2026 WIB. Backend Go berjalan di host dengan PostgreSQL Compose, dan dokter dapat membuka sesi seed melalui frontend. Build image Go masih terhambat proxy Docker.

| Perintah atau pemeriksaan | Hasil |
| --- | --- |
| `git clone` dan `git rev-parse --short HEAD` | BE `c06dad4`, FE `1ee44a5`, sesuai prompt. |
| `git init --initial-branch=main` di `ai-backend` | Repo lokal dibuat. |
| Membaca berkas wajib bagian 2.3 | Alur, kontrak, enum dan selisih didokumentasikan di [00-PEMAHAMAN.md](00-PEMAHAMAN.md). |
| `uv --version`, `python --version`, `ffmpeg -version`, `node --version`, `npm.cmd --version` | uv 0.12.0, Python 3.11.15, FFmpeg 8.1.1, Node 22.23.0, npm 12.0.2. |
| `nvidia-smi --query-gpu=name,driver_version,memory.total --format=csv,noheader` | RTX 4060 Laptop GPU, driver 591.66, 8188 MiB. |
| `uv pip install --python 3.11 --target D:\MedVoice-Tools\cuda12 …` | CUDA Runtime 12.9.79, cuBLAS 12.9.2.10, cuDNN 9.28.1.4. Tes DLL mengembalikan `CUDA result=0, GPU=1` dan `cuDNN=92801` setelah direktori DLL ditambahkan ke `PATH`. |
| Unduh arsip Ollama 0.40.16, periksa SHA-256, jalankan `ollama.exe serve` | Digest cocok. Setelah pemeriksaan awal habis waktu, `/api/version` dan `/api/tags` menjawab HTTP 200. Cloud mati dan daftar model lokal kosong. Penemuan GPU CUDA Ollama habis waktu, lalu Vulkan mendeteksi RTX 4060. Inferensi belum diverifikasi. |
| `docker compose version` dan `docker --host npipe:////./pipe/docker_engine_linux info` | Compose 5.5.1, Engine 29.8.2 melalui endpoint alternatif. |
| `docker compose … config --quiet` | Konfigurasi Compose terisolasi valid. |
| `docker compose … up -d --build --wait` | Gagal dengan exit 1 ketika BuildKit mengambil manifest `golang:1.27-alpine`. Galat `proxyconnect tcp: dial tcp 192.168.65.1:3128: i/o timeout`. |
| `docker compose … up -d --wait postgres`, `docker inspect` dan `pg_isready` | Percobaan awal keluar dengan exit 1 karena PostgreSQL `unhealthy` ketika menyinkronkan disk setelah inisialisasi. Setelah pemulihan, status `running healthy` dan `pg_isready` melaporkan `accepting connections`. |
| Negosiasi PostgreSQL dari Windows | Port publikasi Docker `26432` mengembalikan `WinError 10061`. Relay lokal lewat `docker exec … nc` pada container uji berhasil mendapat respons negosiasi PostgreSQL. Salah satu koneksi awal memerlukan 10,77 detik. |
| `go.exe version` dan `go.exe build -o D:/MedVoice-Tools/be-bin-c06dad4/ ./cmd/migrate ./cmd/seed ./cmd/server` | Go portabel `go1.27.3 windows/amd64`. Ketiga binari berhasil dibangun dari clone BE. |
| `migrate.exe` dengan koneksi ke PostgreSQL Compose terisolasi | Exit 0, `INFO migrasi selesai`. |
| `seed.exe` pada PostgreSQL Compose terisolasi | Tujuh kunjungan hari ini dan enam sesi contoh untuk RS Saya. Percobaan pertama melewati batas waktu seeder. Percobaan kedua menyelesaikan ketujuh RS contoh, lalu Go melaporkan `dependensi siap` dan `/readyz` HTTP 200. |
| `npm.cmd test` | 5 lulus, 0 gagal. |
| `npm.cmd run dev -- --strictPort` sebelum `npm ci` selesai | Gagal dengan exit 1 dan pesan `'vite' is not recognized as an internal or external command`. Pemasangan diulang sebelum menjalankan kembali. |
| `npm.cmd ci --no-audit --prefer-offline` di drive C | `TAR_ENTRY_ERROR ENOSPC: no space left on device, write`. Instalasi diulang dari lockfile pada drive D. |
| `npm.cmd --prefix D:\MedVoice-Tools\fe-deps-1ee44a5 ci --offline --no-audit --logs-max=0` | 38 paket terpasang dan exit 0. npm memberi peringatan untuk `lucide-vue-next` serta memblokir skrip `postinstall` esbuild. |
| `npm.cmd run dev -- --strictPort` di drive D | Vite 6.4.5 siap di `http://localhost:5183/ui/`. |
| `npm.cmd run build` di drive D | Exit 0, 1.650 modul diproses. |
| Smoke test Playwright pada Edge 157 | `/ui/` dan login dokter HTTP 200. Antrean menampilkan tiga kunjungan untuk akun yang diuji. Sesi seed `review` menampilkan enam segmen, delapan butir, delapan kalimat SOAP, dan satu kode. Assertion label gagal pertama kali karena pengodean PowerShell. Pengulangan memakai karakter Unicode yang sama melalui `\u00b7` dan lulus sampai tampilan SOAP. |

Keputusan dan konfigurasi lokal tercatat di [KEPUTUSAN.md](KEPUTUSAN.md). Basis data orientasi dikhususkan untuk seed fiktif.

Usulan pesan commit setelah verifikasi fase selesai

- `ai-backend` — `docs(orientasi): catat kontrak dan verifikasi baseline MedVoice`

## Fase 1 — API dan mode tiruan

Gerbang mode tiruan lulus di stack lokal pada 18 November 2026 WIB. Go dan Vue tidak memerlukan perubahan sumber untuk mengintegrasikan layanan.

| Perintah atau pemeriksaan | Hasil |
| --- | --- |
| `uv lock`, `uv sync --locked` | Lockfile tersedia dan dependensi terkunci terpasang pada Python 3.11.15. |
| `uv run --locked ruff check .` dan `uv run --locked ruff format --check .` | Exit 0, seluruh pemeriksaan lulus. |
| `make lint typecheck test` melalui GNU Make WSL dan `uv.exe` Windows | Exit 0. Ruff, mypy ketat, dan 29 tes lulus. |
| `uv run --locked mypy` | Percobaan awal melaporkan `arg-type` pada handler Starlette. Setelah anotasi handler diselaraskan dengan API Starlette, exit 0 pada 13 berkas. |
| `uv run --locked python -m pytest -q` | Percobaan awal 27 lulus dan 1 gagal karena parser enum omisi membaca komentar pembuka tabel. Setelah parser diarahkan ke komentar kolom `kind`, 29 lulus. Cakupan `app/core` 100% pada mode tiruan. Starlette memberi peringatan deprekasi untuk `httpx` di test client. |
| `uv run --locked python -m app`, `GET /ai/v1/health` | HTTP 200 dengan kunci pada loopback 28000. Tes menyediakan bukti respons 401 tanpa kunci atau dengan kunci salah, termasuk saat handshake WS. |
| Playwright Edge dengan mikrofon sintetis Chromium | Login → persetujuan → perekaman → unggah → pemrosesan → `review`. Butir klinis, sorotan bukti, Terlewat, SOAP, dan `FAKE-LOINC-001` tampil di UI. |
| `docker compose config --quiet` | Exit 0. Build image CPU dan CI GitHub belum diverifikasi. |

Usulan pesan commit `ai-backend` — `feat(ai): tambahkan layanan tiruan dengan pengujian kontrak`.

## Fase 2 — Transkripsi lokal

DoD lulus pada 18 November 2026 WIB. WAV lima menit melewati frontend, Go, dan Whisper. Perbandingan dua model tersedia. `AI_PROVIDER=local` memakai FFmpeg, STT luring, dan jalur pengisian manual sampai analisis nyata tersedia.

| Perintah atau pemeriksaan | Hasil |
| --- | --- |
| `uv lock`, `uv run --locked --extra stt …` | faster-whisper 1.2.1 dan CTranslate2 4.9.0 terpasang. |
| `uv run --locked --extra stt ruff check .`, `ruff format --check .`, `mypy` | Exit 0 pada pemeriksaan pertama setelah menyesuaikan literal tes dan format. |
| `uv run --locked --extra stt python -m pytest -q` | 35 tes lulus, cakupan akhir `app/core` 93,38%. Tes mendekode WAV stereo 8 kHz melalui FFmpeg sungguhan, memeriksa mode, batas durasi, jalur galat, dan penghapusan direktori audio sementara. Model STT pada tes adalah fixture. |
| `ctranslate2.get_cuda_device_count()` dan `get_supported_compute_types('cuda')` | Satu GPU terlihat oleh CTranslate2 4.9.0. `int8_float16` tersedia. |
| `uv export --locked --no-dev --extra stt --no-hashes` dan `pip-audit --disable-pip --no-deps` | Exit 0. Pemindaian melaporkan tidak ada kerentanan yang diketahui pada dependensi runtime yang diekspor. |
| `uv run --locked --extra stt python -m app.models` | Aset kecil diterima. Transfer langsung bobot berjalan lambat, sehingga unduhan rentang HTTP 206 dipakai sebagai cadangan. Bobot diuji dengan SHA-256 sebelum inferensi. |
| eSpeak NG 1.51 dan FFmpeg 8.1.1 | WAV 300,00 detik, mono 16 kHz, 27 giliran dialog fiktif. Referensi diambil dari Lampiran A dengan delapan giliran readback tambahan. Tempo suara sintetis disesuaikan agar durasi lima menit. Audio dan referensi berada di `D:\MedVoice-Tools\roleplay-a-fiktif`. |
| `uv run --locked --extra stt python -m eval.run_stt …` | Kedua snapshot lulus SHA-256. Turbo menghasilkan WER 16,04%, CER 12,50%, 106,212 detik, VRAM puncak 3.502 MiB. Large-v3 menghasilkan WER 4,28%, CER 1,91%, 90,430 detik, VRAM puncak 4.831 MiB. Lihat [laporan STT](../eval/reports/2026-11-18-stt.md). |
| Playwright Edge → unggah WAV fiktif 300 detik melalui FE 5184 | Exit 0. Go memanggil AI lokal dan menyimpan 65 segmen hasil transkripsi. Tab Transkrip tampil dengan segmen nyata. Pengisian SOAP manual aktif selama analisis Fase 3 belum tersedia. |
| `POST /ai/v1/unload` dan `GET /ai/v1/health` | STT beralih dari `loaded` ke `unloaded`; GPU kembali ke pemakaian perangkat sekitar 1.829 MiB. |
| `docker compose -f compose.yaml -f compose.gpu.yaml config --quiet` | Exit 0. Build dan runtime kontainer GPU belum diverifikasi. |

Template [naskah role-play](../eval/datasets/TEMPLATE-NASKAH.md) dan [anotasi emas](../eval/datasets/TEMPLATE-ANOTASI.md) disiapkan untuk pengumpulan data Fase 5 yang dapat berjalan paralel dengan STT.

Usulan pesan commit `ai-backend` — `feat(stt): tambahkan transkripsi lokal dan benchmark audio fiktif`.

## Fase 3 — Ekstraksi, validator dan SOAP berbukti

Gerbang teknis lulus pada 18 November 2026 WIB untuk tiga transkrip fiktif. Hasil ini mengukur jangkar yang ditetapkan, tautan bukti, atribusi kanal campuran, dan penghilangan yang disengaja. Naskah C masih berstatus draf untuk tinjauan dokter sebelum dipakai pada demo.

- `ruff check`, `ruff format --check`, dan `mypy --strict` lulus. `pytest` melaporkan 52 tes lulus dan cakupan `app/core` 93,95%. Lima fragmen emas, Hypothesis, uji pertanyaan tanpa jawaban, konflik, dosis, rencana pemeriksaan, dan transport Ollama ke server loopback tiruan lulus.
- Go lulus `gofmt -l cmd internal`, kedua `go vet`, serta `go test -count=1 -tags=integration ./...` pada database uji kosong. Percobaan awal gagal di `TestLoadDefaults` karena pengujian memuat `HTTP_ADDR=:8090` dari `.env`. Pengulangan hanya memasang `TEST_DATABASE_URL` yang diperlukan paket integrasi.
- FE menghapus teks jumlah kegagalan yang spesifik agar pemberitahuan sesuai dengan pengulangan validasi maksimum tiga kali. `npm test` lulus 5 dari 5 dan `npm run build` exit 0 setelah edit.
- `POST /ai/v1/analyze` ketika model belum terpasang menjawab HTTP 200 dengan `manual=true` dan `items=[]`. Unduhan langsung Qwen `qwen2.5:7b-instruct-q4_K_M` sempat berulang. Unduhan rentang registry resmi sempat terhenti dengan kode curl 56 dan diteruskan dari bagian yang sudah lengkap dengan retry koneksi.
- `eval/run_analysis_smoke.py` menguji A sampai C melalui API lokal dan menangkap jangkar yang hilang serta keterhubungan bukti SOAP. C masih berupa draf fiktif untuk reviewer dokter.
- Percobaan Ollama [pertama](../eval/reports/2026-11-18-analysis-percobaan-1.json) keluar 1. A melewati batas koneksi 120 detik dan masuk mode manual. B serta C masing-masing mengembalikan tujuh butir, semuanya ditolak karena kutipan tidak cocok. Perbaikan membatasi `evidence` pada kutipan sumber dalam skema dan memberi batas 240 detik per panggilan model. Anggaran keseluruhan tetap di bawah timeout Go 20 menit.
- Percobaan Ollama [kedua](../eval/reports/2026-11-18-analysis-percobaan-2.json) keluar 1. Semua skenario menghasilkan SOAP dengan tautan valid. A mendapat 12 kalimat berbukti dalam 110,295 detik, tetapi jangkar hipertensi dan alergi belum lolos. B mendapat dua kalimat berbukti dalam 45,356 detik, dengan tiga dari empat jangkar belum lolos. C mendapat satu kalimat berbukti dalam 32,076 detik, dengan tiga dari empat jangkar belum lolos.
- Ekstraksi kini memilih `quote_id` dari kutipan yang disiapkan layanan. Layanan menyisipkan sendiri kutipan dan indeks segmen, lalu menjalankan validator yang sama. Jendela dibatasi 10 segmen dan tetap bertumpang tindih. `ruff check`, `mypy app eval`, dan `pytest -q` lulus setelah perubahan ini, dengan 53 tes dan cakupan `app/core` 93,22%.
- Percobaan [ketiga](../eval/reports/2026-11-18-analysis-percobaan-3.json) keluar 1. A memenuhi empat jangkar. B kehilangan rencana darah lengkap. C kehilangan obat dan rujukan. A memakai hash prompt sebelumnya karena reloader aktif. Uji [diagnostik B–C](../eval/reports/2026-11-18-analysis-diagnostik-bc.json) mereproduksi kesalahan label negasi dan mendeteksi kedua sebutan yang sengaja disembunyikan.
- Percobaan [keempat](../eval/reports/2026-11-18-analysis-percobaan-4.json) keluar 1. B lulus pada hash prompt baru. A memiliki tautan dan semua jangkar, tetapi ditolak oleh pemeriksaan hash. C memiliki rujukan berbukti dan meninggalkan gabungan dua obat untuk ditinjau. Hasil ini mendorong pemisahan daftar terapi lanjutan dengan dosis eksplisit menjadi kutipan per obat.
- `ruff check` sempat menemukan dua pelanggaran pada penggunaan `zip` berturutan. Setelah memakai `itertools.pairwise`, `ruff check .`, `ruff format --check .`, `mypy app eval`, dan `pytest -q` lulus. Hasil akhir 54 tes dengan cakupan `app/core` 94,28%. Tes regresi memeriksa dosis yang tertukar serta negasi yang berada di luar potongan kutipan.
- `uv run --locked --extra stt python -m eval.run_analysis_smoke --report eval/reports/2026-11-18-analysis-percobaan-5.json` keluar 0. Ketiga skenario lulus pada Qwen `qwen2.5:7b-instruct-q4_K_M@845dbda0ea48` dan hash prompt yang sama. A menghasilkan 19 kalimat SOAP berbukti dalam 45,912 detik, B 11 dalam 29,634 detik, dan C 7 dalam 26,141 detik. Semua jangkar, tautan bukti, serta probe `Terlewat` lulus. A masih memerlukan tinjauan atas satu butir dengan teks kurang didukung dan B atas satu nama obat yang tidak sesuai. [Laporan lengkap](../eval/reports/2026-11-18-analysis-percobaan-5.json)
- Kontrak aturan validator tersedia di [VALIDASI.md](VALIDASI.md). Ollama memakai [keluaran sesuai skema JSON](https://docs.ollama.com/capabilities/structured-outputs).
- [Tata kelola data](DATA-GOVERNANCE.md) mencatat alur penyimpanan dan membedakan Pasal 16 tentang pencatatan klinis, Pasal 21 tentang interoperabilitas, serta Pasal 31 tentang tanda tangan elektronik pada Permenkes 24/2022.

Usulan pesan commit lokal setelah gerbang fase diperiksa

- `ai-backend` — `feat(analyze): tambahkan ekstraksi Ollama dan SOAP berbukti`
- `FE-MEDVOICE` — `fix(review): selaraskan pemberitahuan saat ekstraksi gagal`

## Fase 4 — Terminologi dan pemetaan kode

Gerbang teknis fixture lulus. Tabel resmi, pengimpor format mentah setiap sumber, dan validasi klinis menunggu berkas serta hak penggunaannya.

- `uv run --locked python -m terminology.importers.build --fixture --output .local/terminology-fiktif.sqlite` keluar 0 dan membangun empat sistem dengan 14 entri.
- `uv run --locked python -m eval.run_terminology_smoke --database .local/terminology-fiktif.sqlite --report eval/reports/2026-11-18-terminologi-fiktif.json` keluar 0. Top-1 dan top-5 mencapai 100% pada ICD10 3 kasus, ICD9CM 2 kasus, KFA 5 kasus, dan LOINC 4 kasus. [Laporan fixture](../eval/reports/2026-11-18-terminologi-fiktif.json)
- `pytest -q` menguji 1.000 permintaan pemetaan dengan sistem dan pilihan ranker acak. Tidak ada kode luar tabel yang muncul. Total 58 tes lulus dalam 28,40 detik. Cakupan `app/core` 93,53%. Ruff, format, dan mypy lulus setelah memperbaiki impor yang tidak dipakai, panjang baris, nama modul importer ganda, dan tipe ranker uji.
- `GET /ai/v1/health` dan `POST /ai/v1/analyze` pada port 28005 dengan Qwen lokal dan indeks fixture lulus. A menghasilkan 19 kalimat SOAP berbukti, 10 rekaman status pemetaan kode, dan lima kode saran unik. Setiap kode saran ditemukan kembali dengan `GET /terminology/{system}/codes/{code}`.
- Smoke integrasi lewat proxy Vue 5184 dan Go 28091 memakai Whisper large-v3, Qwen, dan indeks fixture pada AI 28001. `ffmpeg -t 80` menyiapkan potongan WAV sintetis. Klien Node login memakai seed, membuat sesi dengan persetujuan fiktif, mengunggah WAV, memanggil `finish`, dan memeriksa respons `review`. Tes keluar 0 dengan 10 segmen, 7 butir, 7 kalimat SOAP bertaut bukti, 3 saran kode fixture, dan 1 sebutan Terlewat. Total dari login sampai review 115 detik. ID sesi `5a46d448-eb89-49ce-81be-674e7ffd5af6`.
- FTS5/BM25, embedding trigram, dan ranker deterministik fixture sudah diuji. Protokol pemanggilan embedding dan rerank Ollama diuji dengan fixture transport. Jalur model embedding dan rerank sebenarnya bersama tabel resmi belum diverifikasi.

Daftar masukan dan lisensi ada di [panduan terminologi](../terminology/README.md). Usulan pesan commit `ai-backend` — `feat(terminology): tambahkan indeks SQLite dan pemetaan kode terverifikasi`.

## Fase 5 — Evaluasi dan gerbang mutu

Alat evaluasi dan baseline fixture CPU tersedia. Gerbang evaluasi klinis menunggu 30 percakapan fiktif dengan bukti persetujuan, anotasi emas, dan tinjauan dokter serta koder. Perbandingan LLM pada dataset bertinjau, kalibrasi, dan target mutu klinis tetap belum terukur.

- `make eval-gate` berjalan melalui GNU Make WSL dan `uv.exe` Windows, keluar 0 pada satu kasus CPU. Metrik dan batasannya dicatat di [laporan fixture](../eval/reports/2026-11-18-eval-fixture-cpu.md). `eval/thresholds.yaml` memuat ambang fixture dan mengosongkan ambang klinis sampai baseline tersedia.
- `ruff check .`, `ruff format --check .`, dan `mypy` lulus. Pengujian pertama mypy menemukan variabel butir emas dan butir prediksi memiliki nama loop yang sama. Pengulangan setelah pemisahan nama lulus pada 32 file. `pytest -q` lulus 60 tes dengan cakupan `app/core` 93,53%. Salah satu tes menghapus butir yang mendukung SOAP dan memastikan gerbang menolak penurunan recall.
- Workflow GitHub menjalankan `make lint typecheck test eval-gate`. Eksekusi workflow jarak jauh belum diverifikasi. [Kartu model](MODEL-CARD.md) mencatat batas mutu dari uji lokal.

Usulan pesan commit `ai-backend` — `feat(eval): tambahkan pengukuran dan gerbang regresi CPU`.

Pada 18 November 2026 pemilik proyek mengizinkan implementasi fase lanjutan secara lokal. Gerbang klinis tetap mencatat prasyarat dan hasilnya sendiri.

- `uv run --locked python -m eval.capture_local ... --sample-gpu` dan `eval.run_eval` lulus pengumpulan satu WAV sintetis 300 detik. Whisper large-v3 mengukur WER 4,28%, CER 1,91%, transkripsi 103,20 detik, analisis Qwen 76,71 detik, dan puncak VRAM perangkat 6.583 MiB. Pencocokan ketat menemukan 0 dari 5 butir acuan draf. Tekanan darah ditandai karena kutipan menunjuk kalimat sebelumnya. Ketidakcocokan juga mencakup bentuk angka lisan dan perbedaan kepanjangan kalimat dari draf acuan. [Laporan audio](../eval/reports/2026-11-18-eval-a-audio-fiktif.md)
- Bobot Llama 3.1 8B Q4_K_M lolos verifikasi SHA-256. `eval.run_analysis_smoke` keluar 1 dengan model `46e0c10c039e` karena A dan B gagal uji jangkar. Llama memenuhi 8/12 jangkar total, Qwen 12/12, dan kedua model memenuhi 3/3 probe Terlewat. Qwen dipertahankan untuk demo lokal. [Perbandingan](../eval/reports/2026-11-18-perbandingan-llm-fiktif.md)
- Validator memeriksa pasangan tekanan darah utuh di kutipan dan mempertahankan satuan `%` pada bukti asli. Tes regresi memeriksa gabungan angka dari dua pengukuran, padanan `%` dan `persen`, serta satuan yang tidak tercantum dalam bukti. Pytest lulus 66 tes dengan cakupan `app/core` 92,61%. Ruff, mypy, dan gerbang fixture CPU lulus. Evaluasi ulang dengan rekaman lima menit masih diperlukan untuk mengukur dampak pada mutu ekstraksi.
- Paket lokal `Dataset-MedVoice-30` memuat 30 konsultasi sintetis berbahasa Indonesia, masing-masing 10 untuk penyakit dalam, anak, dan saraf. Pemeriksaan lokal mencocokkan 30 checksum WAV, 480 giliran penutur, kanal, dan pembagian 18/6/6. Total audio 8.574,505 detik. Naskah dan transkrip berstatus draf sintetis untuk latihan dan evaluasi awal sambil menyiapkan rekaman manusia serta tinjauan dokter dan koder. [Panduan paket lokal](../../Dataset-MedVoice-30/README.md)

## Fase 6 — Pratinjau langsung

- WebSocket lokal menerima PCM16LE dua kanal, membatasi 15 detik per ucapan, dan menyimpan audio pratinjau di memori. LocalAgreement-2 mempromosikan awalan yang sama dari dua inferensi. Backend melepaskan slot GPU setelah thread inferensi selesai.
- `pytest -q` lulus 64 tes, termasuk dua kanal, pesan akhir, kesalahan model, awalan stabil, dan capture pengukuran dua kanal. Ruff dan mypy lulus. Cakupan `app/core` 92,52%.
- `eval.run_live_smoke` lulus untuk dua WAV sintetis tujuh detik dengan frame 100 ms. Potongan awal menghasilkan partial pertama 3,297 detik dan final 1,493 detik setelah `end`. Potongan tempo 1,65 menghasilkan 1,382 dan 1,325 detik. Satu sampel melampaui target partial 1,5 detik. [Percobaan pertama](../eval/reports/2026-11-18-live-turbo-percobaan-1.json) · [Percobaan kedua](../eval/reports/2026-11-18-live-turbo-percobaan-2.json)
- Playwright pertama merekam audio tetapi gagal menampilkan partial dalam 35 detik. Diagnostik berikutnya melihat `ready`, 140 frame utama, dan satu pesan partial pada relay melalui Vue→Go dalam 16 detik. Pengulangan dengan model lokal berhasil memeriksa partial dan teks final di browser. Tes injeksi putus WebSocket di mode fixture berhasil mempertahankan perekaman dan mencapai review. Pada uji terpisah, penghentian proses AI fixture ketika browser merekam menampilkan status pratinjau tidak tersedia. Timer tetap bergerak, dan rekaman mencapai review setelah AI dinyalakan kembali.

## Fase 7 — Demo lokal

- Tumpukan Compose tersendiri, `scripts/demo-up.ps1`, `scripts/demo-reset.ps1`, dan Playwright tersedia. `demo-up.ps1 -ValidateOnly` lulus pada Docker Desktop lokal. [Panduan demo](DEMO.md) · [Panduan deployment](DEPLOY.md)
- Startup Compose gagal menarik `ollama/ollama:0.40.16` karena proxy Docker Desktop timeout pada `192.168.65.1:3128`. Jalur alternatif native memakai runtime Windows dan database demo tersendiri.
- `demo-up-native.ps1 -RuntimeRoot D:\MedVoice-Tools` keluar 0. PostgreSQL, Go, Vue, AI, dan Ollama lokal aktif. Pemeriksaan HTTP mengembalikan `/readyz` 200, tiga kunjungan A–C setelah `POST /visits/sync`, Whisper `large-v3-turbo` berstatus `loaded`, dan empat sistem terminologi fixture. UI native berjalan pada `http://localhost:5189/ui/`.
- Alur Playwright fixture CPU lulus dari rekam hingga submit dan pengecekan audit. Percobaan pertama gagal karena menunggu halaman terkirim hanya lima detik saat server masih memproses. Pengulangan lulus dalam 1,7 menit dengan penantian hingga 60 detik. Video keluaran berdurasi 45,56 detik tersedia di `.local/demo-backup-cpu-fiktif.webm`.
- WAV sintetis 30 menit (57.600.078 byte) melewati unggah, worker, review, dan audit penghapusan audio dalam 50 detik pada mode fixture CPU. Uji API GPU terpisah memakai WAV 30 menit yang memuat klip fiktif 64,085 detik diikuti hening. Whisper menghasilkan 17 segmen dalam 104,61 detik dan Qwen menghasilkan 14 kalimat SOAP dengan tautan bukti dalam 54,47 detik. Inferensi GPU dengan 30 menit dialog berkelanjutan belum diukur. [Laporan audio 30 menit](../eval/reports/2026-11-18-audio-30menit-jeda-fiktif.json)
- Provider Ollama loopback yang menahan respons menghasilkan HTTP 200 dengan `manual=true` dan `items=[]` dalam 5,53 detik melalui uji API.
- Uji kegagalan saat pemrosesan menghentikan proses AI fixture setelah unggah dan sebelum `finish`. Go menyimpan status `failed` dengan `ai_connect`, mengirim pemberitahuan pengisian manual, lalu menerima `PUT /soap` dengan origin `dokter_baru`. AI fixture dipulihkan setelah uji.
- Percobaan awal dengan Whisper dan Qwen mencapai review dan menyorot sumber di browser. Sampel 53 detik menghasilkan nol sebutan Terlewat, sehingga tes berhenti sebelum verifikasi kode dan submit. Startup kontainer offline belum terverifikasi.
- Uji Playwright terpisah `--grep 'draf nyata'` membuka draf dari percobaan Whisper–Qwen, menyorot sumber, menyunting SOAP, lalu menyetujui, mengirim pada adapter SIMRS lokal, dan memeriksa tiga entri audit. Exit 0 dalam 1,1 menit.
- Tiga latihan Playwright native lulus dengan rekaman fiktif A yang sama. Latihan pertama membuka pasien A dari antrean. Latihan kedua dan ketiga memakai Sesi Manual untuk pasien fiktif yang sama. Setiap latihan memeriksa teks sementara dan final, sorotan sumber, Terlewat, kode fixture, sunting SOAP, persetujuan, pengiriman internal, dan tiga entri audit. Video latihan pertama berdurasi 155,20 detik tersedia di `.local/demo-backup-native-fiktif.webm`.
- Suite Playwright pada mode fixture CPU memeriksa alur penuh dan putusnya pratinjau dalam sesi terpisah. Kedua skenario lulus. Tes yang membutuhkan ID draf Whisper–Qwen dilewati pada suite fixture dan sudah lulus pada eksekusi terpisah.

Usulan pesan commit `ai-backend` — `feat(demo): tambahkan pratinjau dan demo MedVoice lokal`.

## Fase 8–9 — Persiapan lokal

- Resolusi referensi SATUSEHAT memeriksa tenant dan dokter, dengan registrasi opsional dari konfigurasi Go. Adapter menolak kode fiktif sebelum memanggil OAuth atau FHIR. `go test ./internal/pkg/simrs ./internal/pkg/config ./cmd/server` dan `go vet ./...` lulus. Pengujian memakai server loopback. Konfigurasi PSrE, kredensial sandbox, identitas fasilitas, dan spesifikasi SIMRS masih diperlukan untuk pengujian resmi.
- `go test ./...` lulus. `go test -race ./...` memerlukan cgo, dan pengulangan paket SIMRS dengan `CGO_ENABLED=1` melaporkan bahwa GCC tidak tersedia di `PATH`.
- [Paket persiapan pilot](PILOT.md) mencakup deployment, DPIA, respons insiden, retensi, integrasi, dan pekerjaan setelah pilot. Pengembangan fitur klaim yang memerlukan pilot menunggu pilot dimulai.

Usulan pesan commit `BE-MEDVOICE` — `feat(simrs): siapkan resolusi referensi SATUSEHAT dan seed demo`.

## Pelatihan akurasi — P0 Orientasi dan baseline (19 November 2026)

Prompt kerja: `PROMPT-MEDVOICE-PELATIHAN-AKURASI.md`. Semua angka 30 kasus berlabel **draf, belum ditinjau klinisi; suara sintesis TTS**.

| Perintah atau pemeriksaan | Hasil |
| --- | --- |
| `make` | Tidak terpasang di Git Bash Windows. Target dijalankan langsung: `uv run --locked ruff check .`, `ruff format --check .`, `mypy`, `python -m pytest`. |
| Gerbang sebelum commit awal | Ruff, format, mypy lulus. Pytest 66 lulus, cakupan `app/core` 92,61%. |
| `git commit` awal `bb1958c` | `.gitignore` mengecualikan `.local/`, `.venv/`, cache, `.env`, WAV/WebM, bobot model, dan hasil Playwright. 96 berkas, tanpa rahasia atau audio (diperiksa dengan `git diff --cached --name-only`). |
| BE/FE | Belum di-commit, sesuai prompt. BE `c06dad4`: 6 berkas berubah + 2 baru (`simrs/refs.go`, `simrs/satusehat_test.go`) untuk resolusi SATUSEHAT dan seed demo (Fase 8–9). FE `1ee44a5`: 6 view berubah (pemberitahuan dan tata letak). Keduanya dipakai demo native saat ini; commit ditunda ke titik beku. |
| `tests/test_gold30.py` sebelum berkas emas ada | Gagal saat koleksi (`load_gold` belum ada), sesuai harapan. |
| `gold30_draft.json` `552962f` | 30 kasus, 249 butir dari naskah. 5 tes lulus, termasuk bukti verbatim dan split 18/6/6 sama dengan manifest. sha256 di `eval/datasets/GOLD-CHANGELOG.md`. |
| `scripts/eval30.ps1 -Name baseline-v1-teks -Mode text -Splits train,validation` | 24 kasus melalui layanan AI evaluasi port 28020 (`large-v3-turbo`, Qwen `845dbda0ea48`, prompt `250a55c417e4`). Proses penilaian lama dihentikan karena edit distance Python murni lambat; observasi utuh dan dinilai ulang dengan `--score-only` (3 detik setelah memakai Levenshtein rapidfuzz). [Laporan](../eval/reports/2026-11-19-baseline-v1-teks.md) |

Baseline v1 (teks referensi, 24 kasus): recall butir ketat 0,174, ternormalisasi 0,463 (validation 0,458), presisi ternormalisasi 0,174, 628 butir untuk 201 butir emas, SOAP tanpa bukti 0, analisis p50 56,1 dtk / p95 73,7 dtk untuk dialog ±5 menit.

## Pelatihan akurasi — P1 Diagnosis jalur audio → analisis

Observasi audio A 18 November (`.local/preflight`) dinilai ulang dengan metrik baru. Rincian per butir: [diagnosis audio A](../eval/reports/2026-11-19-diagnosis-audio-a.md).

| Butir acuan audio A | Penyebab | Keterangan |
| --- | --- | --- |
| Kepala sering pusing di belakang | (c) metrik | Kutipan benar, `ratio` teks < 90 karena teks model lebih panjang. Cocok pada metrik ternormalisasi. |
| Tensinya 158 per 96 | (b) kutipan | Model memilih `quote_id` "Baik, saya periksa dulu ya". Diperbaiki dengan penjangkaran ulang (`f0dfe4c`). |
| Gatal-gatal setelah amoksisilin | (a) STT + (b) | STT menulis "datal-datal"; kutipan tanya-jawab hanya memuat "Ada, dok". Penjangkaran ulang memindah ke kalimat jawaban kedua. |
| Amlodipin 10 mg 1x sehari | (c) metrik | "satu" vs "1" dan teks lebih panjang. Cocok pada metrik ternormalisasi. |
| HbA1c 8,2 persen | (a) STT + (b) omisi | STT menulis "person"; tidak ada butir HbA1c. |

"SOAP kosong di laporan" ternyata salah baca: `soap: []` adalah daftar kegagalan. Observasi memuat 25 kalimat SOAP, 0 tanpa bukti. Recall ternormalisasi observasi lama 0,4 (ketat 0).

| Tes regresi | Hasil |
| --- | --- |
| `test_bp_quote_points_to_answer`, `test_allergy_fact_in_second_answer_sentence` | Gagal sebelum perbaikan (bukti tetap kalimat sebelumnya), lulus setelah penjangkaran ulang. |
| `test_negation_across_turns` | Lulus untuk kutipan gabungan dan untuk "Tidak." yang dijangkar ulang ke kutipan gabungan. |
| `test_strict_metrics_unchanged` | Metrik ketat fixture CPU identik dengan snapshot sebelum perubahan. |

## Pelatihan akurasi — P2 Pengerasan skenario demo (berjalan)

Label semua angka: **draf, belum ditinjau klinisi; suara sintesis TTS**.

### Perubahan dan bukti

| Tugas | Commit | Bukti |
| --- | --- | --- |
| P2.1 Normalisasi angka lisan | `29628f5` | `tests/test_numbers.py`: 30 kasus persis dari prompt dan tambahan, properti idempoten Hypothesis, teks non-bilangan tidak berubah. Survei 30 transkrip: konversi `158/96 mmHg`, `36,8 °C`, `162 mg/dL`, `A1c 8,2%` sesuai. |
| P1.1 Metrik ternormalisasi | `b195d0e` | `tests/test_eval_metrics.py`: metrik ketat identik dengan snapshot; angka lisan cocok; status salah ditolak; relaksasi penutur hanya pada audio campuran. |
| Penjangkaran ulang kutipan | `f0dfe4c` | `tests/test_analyze_regressions.py` (tekanan darah, alergi kalimat kedua, negasi lintas giliran). |
| P2.4 Batas waktu analisis | `367abd2` | `test_ollama_timeout_falls_back_to_manual`: provider menahan 5 dtk, `manual=true` < 1,5 dtk dengan batas 0,5 dtk. |
| P2.3 Kamus v1, koreksi pembicara, dedup jendela | `62ec1cf` | `tests/test_lexicon.py`; `test_speaker_correction_last_value_wins`, `test_correction_with_bukan_keeps_first_value`, `test_overlapping_windows_no_duplicates` gagal sebelum perbaikan dan lulus sesudahnya. |
| Aturan status/bidang validator | `2e11cc7`, `a03b86d` | `tests/test_validate_rules.py` (18 kasus). |
| P2.5 Prompt v2 | `0a0b590` | Ditolak oleh gerbang validation (ADR 011). |
| Konfigurasi demo `large-v3` | `38a7772` | ADR 012, laporan `stt-large-v3*.json`. |
| Warmup prime Qwen | `7932140` | `test_llm_prime_loads_and_releases_model`. |
| Ekstraksi jendela paralel | `2626837` | `test_parallel_windows_match_sequential_and_are_faster`. Tanpa restart Ollama dengan `OLLAMA_NUM_PARALLEL`, A tetap 50–51 dtk vs 52–54 dtk (Ollama mengantre). |

### Angka 24 kasus (mode teks, prompt v1)

| Run | Recall norm | Presisi norm | Recall norm validation | SOAP tanpa bukti | Analisis p50/p95 |
| --- | --- | --- | --- | --- | --- |
| Baseline v1 (`bb1958c`) | 0,463 | 0,174 | 0,458 | 0 | 56,1 / 73,7 dtk |
| Normalisasi + jangkar ulang + kamus + aturan status | 0,687 | 0,254 | 0,792 | 0 | 43,1 / 57,0 dtk |
| + aturan bidang (validation saja) | - | - | **0,813** (presisi 0,260) | 0 | - |
| Prompt v2 (ditolak) | 0,642 | 0,263 | 0,542 | 0 | 48,0 / 63,3 dtk |

Laporan: [baseline v1](../eval/reports/2026-11-19-baseline-v1-teks.md) · [v2 validator](../eval/reports/2026-11-19-v2-validator-p1-teks.md) · [aturan bidang](../eval/reports/2026-11-19-v3-validator-p2-val-teks.md) · [prompt v2](../eval/reports/2026-11-19-v2-prompt2-teks.md)

`soap_unsupported_auto` sempat terbaca 0,168 setelah normalisasi angka. Ke-91 kalimat yang terhitung memiliki bukti verbatim di transkrip yang dinormalisasi layanan; pemeriksa SOAP diperbaiki agar mencari pada kedua bentuk (`c08c59b`) dan kedua run kembali 0.

### STT (6 kasus validation, audio campuran TTS)

| Model | WER norm | Recall angka | Recall negasi | Faktor waktu |
| --- | --- | --- | --- | --- |
| large-v3-turbo | 0,321 | 0,62 | 0,90 | 0,069 |
| large-v3 | 0,154 | 0,97 | 1,00 | 0,215 |

### Uji cepat audio skenario demo (large-v3, kode `2626837`)

| Konfigurasi | Hasil | STT | Analisis |
| --- | --- | --- | --- |
| A campuran (181 dtk) | Gagal 4/4: Whisper menulis "Tensinya 458 per 96"; validator menandai `tanda_vital_di_luar_batas` | 37–40 dtk | 50–59 dtk |
| A dua kanal | Lulus 1/1 | 46 dtk | 62 dtk |
| B campuran (72 dtk) | Lulus 1/1 | 21 dtk | 22 dtk |
| B dua kanal | Lulus 1/1 | 22 dtk | 17 dtk |

Hasil deterministik: empat percobaan A campuran menghasilkan 29 butir yang sama.

### Iterasi uji stabilitas A/B (19 November, siang)

| Run | Konfigurasi STT | Kode | Lulus 5/5 | Catatan |
| --- | --- | --- | --- | --- |
| v1 | large-v3 | `2626837` | 6/12 | 0 SOAP tanpa bukti, 0 dugaan jadi pasti, probe Terlewat 60/60. [Laporan](../eval/reports/2026-11-19-stabilitas-ab-v1.md) |
| v2 | + pemecahan kalimat `word_timestamps` + hotword demam | `98b8f06` | dihentikan | A tempo 0,9 kehilangan kalimat diagnosis dan muncul kalimat kembar. `word_timestamps` mengubah decoding; ditolak. |
| v3 | + pemecahan proporsional + demam | `84a971f` | 9/12 | Waktu naik (B 44 → 62 dtk). Hotword demam kemudian merugikan STT validation; dicabut. [Laporan](../eval/reports/2026-11-19-stabilitas-ab-v3.md) |
| v4 | + pemecahan proporsional, tanpa demam | `185925e` | dihentikan | A dua kanal dasar gagal: interpolasi menaruh jawaban alergi 60 dtk setelah pertanyaannya. Pemecahan ditolak. |
| v5 | large-v3 seperti v1 | `c106539` | lihat laporan v5 | Konfigurasi demo final. Waktu run ini bising karena laptop dipakai proses lain (lihat di bawah). |

Pelajaran yang dicatat: pada suara eSpeak, salah dengar satu angka ("158" → "458") berpindah antarvarian setiap kali prompt Whisper berubah. Perbaikan seperti itu tidak dikejar per varian; validator menandai nilai di luar batas, dan uji suara manusia diperlukan sebelum mengklaim akurasi angka.

Gerbang anti-hafalan menolak tiga perubahan yang menolong skenario demo tetapi menurunkan validation: prompt v2 (recall 0,792 → 0,542), kutipan tanya + jawaban utuh (0,813 → 0,771), jendela 20 segmen (0,813 → 0,771), dan hotword "demam" (STT angka 1,00 → 0,94).

## Revisi Desember 2026 (prompt revisi A–D)

Dikerjakan 11 Desember 2026 WIB di laptop pengembangan tanpa GPU yang memadai (MX110 2 GB), tanpa bobot Whisper, tanpa Ollama, dan tanpa audio uji. Semua perubahan **belum di-commit**. Keputusan produk dari pemilik pekerjaan: label "Hari Masuk Rumah Sakit" dengan pengaturan per RS, ringkasan hanya-baca dengan tombol salin, filter tanggal memakai `created_at` (maks. 366 hari), S ke SIMRS berupa teks per periode dengan judul, STT final `large-v3` dan turbo hanya untuk pratinjau.

### A. STT lebih tajam

- `STT_MODEL` bawaan kode kini `large-v3` (sebelumnya turbo; lihat ADR 012 dan 014). Pratinjau langsung bisa memakai model terpisah lewat `STT_LIVE_MODEL`/`STT_LIVE_MODEL_PATH`; kosong = model final yang sama. Kegagalan model pratinjau tidak mengubah status sehat model final.
- Parameter decoding (`STT_TEMPERATURE`, ambang kompresi/log-prob/no-speech, penalti pengulangan) dan VAD (`STT_VAD_*`) bisa diatur; semuanya bawaan `None` sehingga perilaku lama tidak berubah sampai dievaluasi di GPU.
- Prompt Whisper v2 (kalimat alami tanpa angka + hotword berprioritas, tidak memotong istilah di tengah) tersedia di balik `STT_PROMPT=v2`; bawaan tetap v1.
- Koreksi pasca-STT hanya untuk transkrip final: aturan ejaan umum (angka + "person" → persen, angka + "mili gram" → miligram, dsb.) dan kamus salah-dengar kata utuh (`app/lexicon/koreksi_dengar.json`, satu entri: "datal-datal"). Keduanya berasal dari kegagalan yang sudah tercatat di bagian STT di atas, bukan dari teks uji.
- FE: indikator mutu input mikrofon (terpotong/terlalu pelan) dan batasan `getUserMedia` eksplisit. BE: pengurutan segmen dua kanal dipisah ke `orderSegments` dan diuji.

### B. Ringkasan transkrip

- `AnalyzeResult.summary` + `summary_status` (`ok`/`kosong`/`gagal`/`nonaktif`). Ringkasan disusun LLM lokal per potongan (map-reduce) setelah ekstraksi; kalimat yang memuat angka, satuan, obat, atau istilah klinis yang tidak ada di transkrip ditolak dan diminta ulang (maks. 3 percobaan), lalu jatuh ke `gagal`. Transkrip < 12 kata → `kosong`. `ANALYSIS_SUMMARY=false` mematikannya.
- Disimpan di `consult.transcript` (migrasi 000010), ikut dihapus saat retensi, tidak masuk audit/log. Ditampilkan hanya-baca di tab Transkrip dengan label "Ringkasan AI, belum diverifikasi"; tidak dikirim ke SIMRS.

### C. Subjektif per periode

- S disusun deterministik dari butir tervalidasi (`app/core/subjective.py`): frasa waktu ("sejak 3 hari", "2 minggu lalu") membentuk periode, butir tanpa frasa waktu mewarisi periode yang sedang dibicarakan, sisanya ke hari masuk. Blok diurutkan dari yang paling lama. Polaritas (+)/(−) dari `status` butir. Obat yang dilaporkan pasien masuk S.
- Kontrak: `AnalyzeRequest.admission_label`, `SOAPSentence.period_label/period_order`; migrasi 000011 (kolom periode + CHECK hanya untuk S) dan 000012 (`tenant.client.soap_period_anchor`). Admin RS mengatur jangkar di Pengaturan → "Label periode Subjektif" (`PUT /admin/settings/clinical`, audit `admin.clinical_set`, hanya nilai lama/baru jangkar).
- Payload SIMRS: S = satu baris per periode, "judul\nparagraf"; kalimat tanpa judul tetap satu per baris.
- FE: S tampil sebagai blok berjudul dengan paragraf naratif; penanda (+) tebal dan (−) abu-abu, tetap berupa teks. Mode "Edit per kalimat" untuk mengubah judul, menambah periode/kalimat, menghapus, dan mengurutkan blok; autosimpan mengirim periode.

| Split (data fiktif, `eval/datasets/subjektif_referensi_fiktif.json`) | Periode | Urutan | Polaritas | Halusinasi | Negatif lengkap | Format |
| --- | --- | --- | --- | --- | --- | --- |
| train (1 kasus) | 0,950 | 1,000 | 0,950 | 0 | 0,909 | 1,000 |
| validation (2 kasus) | 0,929 | 1,000 | 0,893 | 0 | 0,857 | 1,000 |

Laporan: [subjektif train/validation](../eval/reports/2026-12-11-subjektif-train-validation.md). Tidak ada baseline sebelumnya karena S per periode adalah fitur baru. Batas yang diketahui dan **sengaja tidak disetel pada validation**: temuan normal ("BAB biasa") diberi (+); pertanyaan "Sekarang …" setelah pembahasan riwayat tidak dikenali sebagai kembali ke hari masuk; obat berstatus dinegasi tetap di P karena status tidak membawa pembicara.

### D. Filter tanggal Riwayat Sesi

`GET /sessions?from&to` (tanggal lokal RS, inklusif, maks. 366 hari, galat `CONSULT_INVALID_DATE*`), pintasan "Hari ini", "7 hari terakhir", "Bulan ini", "30 hari terakhir", filter di URL, ekspor CSV seluruh hasil terfilter (maks. 1000 baris). Batas hari dihitung dari komponen tanggal lokal, bukan `toISOString()`.

### Pemeriksaan yang dijalankan

| Pemeriksaan | Hasil |
| --- | --- |
| ai-backend `ruff check .`, `ruff format --check`, `mypy` | Lulus; mypy 53 berkas tanpa isu. |
| ai-backend `pytest` (dengan cakupan) | 221 lulus, 1 dilewati, cakupan 95,84%. Termasuk tes kontrak enum ringkasan dan gerbang set referensi S. |
| BE `gofmt -l`, `go vet ./...` (juga `-tags integration`) | Bersih. |
| BE `go test -count=1 -tags=integration ./...` pada PostgreSQL 16 | Lulus, termasuk e2e dengan migrasi 000010–000012. |
| Migrasi `-down 3` lalu naik lagi pada basis data uji | Lulus. |
| FE `npm test`, `npm run build` | 21 lulus; build lulus. |
| Playwright Edge headless (provider AI palsu) | Kartu ringkasan tampil; blok S dapat diberi judul, ditambah, diurutkan; PUT soap membawa periode hanya untuk S; mode baca menampilkan penanda; salin memberi "judul\nparagraf"; bertahan setelah muat ulang. Pengaturan jangkar menolak "12 Poli", menyimpan "Datang ke   Poliklinik" sebagai "Datang ke Poliklinik", lalu dikembalikan ke bawaan. Filter Riwayat Sesi lulus 7 langkah termasuk ekspor CSV. |

### Belum diverifikasi

- WER/CER, recall angka/negasi, dan faktor waktu untuk `large-v3` vs turbo pratinjau, prompt v2, parameter decoding/VAD, serta koreksi salah-dengar pada audio: perlu GPU, bobot model, dan audio uji (`scripts/compare-stt.ps1`, `eval/run_eval30.py`). Sampai itu, semua parameter baru tetap bawaan lama dan `STT_PROMPT=v1`.
- Mutu ringkasan dengan LLM nyata (Ollama lokal tidak tersedia); yang teruji hanya penjaga fakta, map-reduce, dan jalur gagal dengan provider tiruan.
- Mode S dengan LLM terkendali tidak dibuat; S sepenuhnya deterministik (ADR 016).
- `go test -race` tidak bisa dijalankan (CGO dan gcc tidak tersedia di mesin ini).
- Uji suara manusia untuk indikator mutu mikrofon.