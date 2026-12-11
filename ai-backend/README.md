# MedVoice AI

Layanan Python untuk backend Go MedVoice. Fase 1 memakai mode `fake` dengan data fiktif untuk verifikasi API dan alur review. Perlakukan kode berawalan `FAKE-` sebagai fixture uji.

## Jalankan lokal

Siapkan Python 3.11 dan `uv`. Tempatkan clone BE dan FE di samping direktori ini agar tes bisa membaca kontrak keduanya.

```powershell
Copy-Item .env.example .env
```

Isi `AI_SERVICE_KEY` di `.env` dengan nilai yang sama seperti konfigurasi pengembangan Go sebelum menyalakan layanan.

```powershell
uv sync --locked
uv run --locked python -m app
```

App mendengarkan di `127.0.0.1:8000` secara bawaan. Ubah `API_HOST_PORT` dan target Go bersama-sama bila port terpakai. Di mesin orientasi Frontier, port AI yang disiapkan adalah 28000.

Mode CPU dalam Docker dapat dijalankan dengan `docker compose up -d --build --wait`. Untuk Go dalam Docker, `AI_BACKEND_URL_COMPOSE` harus menunjuk ke port AI yang dipublikasikan. Ollama tersedia melalui profil `models` untuk fase tahap berikutnya.

## Transkripsi lokal

Pasang FFmpeg pada `PATH`. Untuk GPU, pastikan proses Python dapat memuat cuBLAS CUDA 12 serta cuDNN 9. Gunakan `STT_DEVICE=cpu` dan `STT_COMPUTE_TYPE=int8` jika menjalankan CPU.

```powershell
uv sync --locked --extra stt
uv run --locked --extra stt python -m app.models --model large-v3
```

Unduhan hanya dilakukan oleh perintah `app.models` atau target `make models`. Set `AI_PROVIDER=local`, `STT_MODEL=large-v3`, dan `STT_MODEL_PATH` ke direktori snapshot yang dicetak. Turbo boleh dipasang sebagai model pratinjau live lewat `STT_LIVE_MODEL` dan `STT_LIVE_MODEL_PATH` (lihat `.env.example`). Jalankan dengan `uv run --locked --extra stt python -m app`. Mode lokal menyediakan transkrip nyata. Bawaan `ANALYSIS_PROVIDER=manual` membuka pengisian SOAP manual.

Untuk kontainer GPU, set `STT_MODEL_HOST_PATH` ke snapshot lokal yang sudah lengkap dan dapat dibaca UID 65532. Jalankan `docker compose -f compose.yaml -f compose.gpu.yaml up -d --build --wait` pada host dengan dukungan GPU NVIDIA pada Compose.

Untuk mengukur WER, CER, faktor waktu nyata, dan memori GPU pada audio fiktif, jalankan `uv run --locked --extra stt python -m eval.run_stt --audio contoh.wav --reference contoh.txt --report eval/reports/stt.json`. Gunakan WAV dan teks referensi UTF-8 tanpa nama pembicara. Pembacaan VRAM mencakup seluruh pemakaian perangkat GPU 0.

## Analisis lokal dalam verifikasi

Jalankan Ollama lokal dan unduh model secara eksplisit melalui `make models MODEL_ARGS=--llm`. Atur `OLLAMA_EXECUTABLE` bila perintah `ollama` tidak ada pada `PATH`. Set `ANALYSIS_PROVIDER=ollama` bersama `AI_PROVIDER=local`. Konfigurasi bawaan menargetkan `http://127.0.0.1:11434` dan `qwen2.5:7b-instruct-q4_K_M`.

Layanan melepas STT sebelum meminta analisis Ollama, lalu melepas LLM setelah analisis. Keluaran ekstraksi diperiksa [validator dan penyusun SOAP](docs/VALIDASI.md). Pemilihan kode tetap memakai fase terminologi yang terpisah.

Untuk memeriksa tautan sumber, jangkar klinis, dan Terlewat pada fixture fiktif A–C, jalankan `uv run --locked --extra stt python -m eval.run_analysis_smoke --report eval/reports/analysis.json` dengan konfigurasi layanan dan port yang sama. Opsi `--scenario` membatasi uji ke ID yang dipilih.

## Verifikasi

```text
make lint typecheck test
```

Pada mesin tanpa GNU Make, jalankan `uv run --locked ruff check .`, `uv run --locked ruff format --check .`, `uv run --locked mypy`, dan `uv run --locked pytest`. CI menggunakan `MEDVOICE_CONTRACT_TOKEN` dengan izin baca dua repo kontrak di GitHub.

Lihat [progres verifikasi](docs/PROGRESS.md), [kontrak integrasi](docs/00-PEMAHAMAN.md), dan [alur serta retensi data](docs/DATA-GOVERNANCE.md).

## Evaluasi fiktif

`make eval-gate` menjalankan transkripsi dan analisis fixture CPU, membandingkan hasil dengan referensi independen, dan menghasilkan laporan di `.local`. [Kartu model](docs/MODEL-CARD.md) mencantumkan hasil model yang telah diukur.

Untuk data role-play fiktif yang ditinjau, isi referensi sebagai array JSON `GoldCase` dan satu observasi per kasus sebagai array JSON `Observation`. Skema berada di `eval/run_eval.py`. Observasi memuat transkrip model, respons `AnalyzeResult`, latensi per tahap, serta VRAM puncak bila tersedia. Tambah `unsupported_soap_indexes` untuk kasus yang kalimat SOAP-nya telah ditinjau manual. Gunakan `--reviewed` setelah data memenuhi syarat jumlah, durasi, spesialisasi, persetujuan, dan tinjauan klinis.

`eval.capture_local` mengumpulkan hasil STT dan analisis dari API loopback. Manifest berisi `id`, `source` bernilai `fiktif`, dan path relatif `mixed` atau sepasang `dokter` dan `pasien`. Simpan transkrip dan keluaran mentah di `.local`.

```powershell
uv run --locked python -m eval.capture_local --gold .local/gold.json --recordings .local/recordings.json --audio-dir .local/audio --output .local/observed.json --sample-gpu --reviewed
```

```powershell
uv run --locked python -m eval.run_eval --gold .local/gold.json --observed .local/observed.json --report eval/reports/evaluasi --reviewed
```

Cocok butir membutuhkan bidang dan status yang sama, kutipan yang dapat ditelusuri, dan kemiripan teks paling sedikit 90. Pemeriksaan otomatis SOAP menguji hubungan bukti dan kesetaraan teks pada templat penyusun saat ini. Laporan memisahkan hasil pemeriksaan itu dari penilaian manusia. Ambang klinis diisi setelah baseline dari data bertinjau tersedia. [Template naskah](eval/datasets/TEMPLATE-NASKAH.md), [template anotasi](eval/datasets/TEMPLATE-ANOTASI.md), [terminologi](terminology/README.md).
