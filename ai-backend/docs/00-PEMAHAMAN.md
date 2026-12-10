# Pemahaman MedVoice

Orientasi 18 November 2026 WIB. Sumber utama adalah `BE-MEDVOICE` pada `c06dad4` dan `FE-MEDVOICE` pada `1ee44a5`. Berkas wajib pada bagian 2.3 prompt sudah dibaca, termasuk `LiveChunk` dan `SearchCodes` di `consult.service.go`. Dokumen ini mencatat kontrak yang akan dipakai saat membangun AI.

## Alur data

1. Vue melayani `/ui/` dan memproksi `/v1` ke Go `/api/v1`. Dokter membuka antrean SIMRS, mencatat persetujuan pasien atau wali, lalu membuat sesi berstatus `recording`. Go menegakkan lingkup RS dan izin pada tiap tindakan.
2. Browser merekam audio penuh lewat `MediaRecorder` dan mengunggah kanal `mixed` atau pasangan `dokter` dan `pasien`. Setelah `finish`, Go menandai sesi `processing`, mengantrekan lima job, dan worker mengklaim `stt` lewat `SKIP LOCKED`.
3. Worker meminta `/transcribe` untuk setiap berkas, memberi label pembicara menurut nama kanal, membuang segmen kosong, mengurutkan gabungan menurut waktu awal dan akhir, lalu memberi `idx` mulai dari nol. Pada konfigurasi bawaan, worker membuang audio setelah percobaan STT, termasuk kegagalan, dan mencatat penghapusannya. Transkrip yang berhasil disimpan memiliki batas retensi per RS atau nilai bawaan 30 hari.
4. Satu panggilan `/analyze` memenuhi job `extract`, `validate`, `map_codes`, dan `soap`. Go menyimpan butir, omisi, kode, dan draf SOAP beserta audit dalam satu transaksi. Kegagalan STT/analisis atau `manual=true` mengarahkan sesi ke `failed` dan pengisian SOAP manual. `codes_error` hanya menggagalkan job `map_codes` sehingga draf masih masuk `review`.
5. Vue menautkan butir ke segmen lewat `segment_idxs` dan SOAP ke butir lewat ID yang dipetakan Go. Panel Terlewat menautkan menurut waktu. Dokter menyimpan versi SOAP, mengakui kalimat bertanda, menyetujui, lalu mengirim. Adapter `internal` mencatat pengiriman lokal. Audit menyimpan metadata serta identitas pelaku perubahan.
6. Jalur pratinjau memakai `AudioWorklet`, detektor energi, dan WebSocket. Browser mengirim token di pesan pertama. Go memeriksa izin, origin, dan status sesi sebelum menyambung ke Python dengan kunci layanan. Gangguan relay berdiri sendiri dari perekaman penuh. Halaman Status Sistem memerlukan izin `system:read`.

## Kontrak Python dan Go

Semua jalur di bawah memakai prefiks `/ai/v1` dan header `X-AI-Service-Key`. Respons AI berupa JSON langsung. Go mereduksi kegagalan HTTP menjadi kode, mengabaikan isi galat, dan menunggu sampai `AI_TIMEOUT` (20 menit bawaan) untuk panggilan penuh.

| Jalur | Bentuk dan batas yang dipakai Go |
| --- | --- |
| `GET /health` | `reachable`, objek `stt` dan `llm`, daftar `terminology` dengan `code`, `version`, `count`. Go menetapkan `reachable=true` setelah berhasil mendekode respons. Batas 3 detik. |
| `POST /warmup`, `POST /unload` | Tanpa body. Go mengabaikan respons selain status HTTP dan memakai batas 15 detik. |
| `POST /transcribe` | Multipart `file` dan `mode` (`""`, `1`, `p`, `r`). Respons `model`, `language`, `segments` berisi `idx`, `start_ms`, `end_ms`, `text`, dan `speaker` opsional. Go mengisi ulang `idx` dan `speaker` untuk hasil penuh. Mode pratinjau punya batas 60 detik, dengan unggahan Go maksimal 5 MiB. |
| `POST /analyze` | `segments` dengan indeks dan pembicara dari Go. Respons `model`, `prompt_version`, `attempts`, `manual`, `dropped`, `low_quality`, `items`, `missed`, `codes`, `codes_error`, `soap`. Kode dan bukti SOAP merujuk posisi di `items`, sedangkan butir dan omisi merujuk `idx` masukan. |
| `GET /terminology/{system}/search` | `q` minimal dua karakter, `limit` bawaan 10 dan maksimal 25 di Go. Respons daftar `{code, display}`. |
| `GET /terminology/{system}/codes/{code}` | `{code, display}` atau 404 jika kode absen. Go memakai batas 15 detik untuk kedua jalur terminologi. |
| `WS /stream` | `start`, `end`, `bye` dan frame ≤64 KiB, berisi satu byte kanal diikuti PCM16LE mono 16 kHz. Go meneruskan `t`, `ch`, `id` tanpa `start_ms`. Klien menunggu `ready` sebelum mengirim audio, lalu membaca `status`, `partial` (`stable`, `tail`), `final`, `drop`, dan `error`. Ping browser hanya mereset batas diam 90 detik di Go. Kanal `0` dan `1` dipakai ketika dua mikrofon aktif. |

## Batasan penyimpanan dan tampilan

| Objek | Nilai dan batas |
| --- | --- |
| Segmen | `dokter`, `pasien`, `tidak_diketahui`. `start_ms >= 0`, `end_ms >= start_ms`, `idx` unik per transkrip. |
| Butir | `dinyatakan_dokter`, `dilaporkan_pasien`, `dinegasi`, `direncanakan`. Putusan `diterima`, `ditandai`, `ditolak` (SQL juga menerima NULL). Posisi unik per ekstraksi. |
| Field Vue | `keluhan_utama`, `keluhan_lain`, `riwayat`, `alergi`, `tanda_vital`, `pemeriksaan_fisik`, `penunjang`, `diagnosis`, `obat`, `tindakan`, `edukasi`, `rencana`. |
| Omisi | Aplikasi memakai `obat`, `angka_satuan`, `istilah_vocab`. Go menerima indeks segmen dari AI, lalu menyajikan waktu untuk navigasi di Vue. |
| Kode | SQL menerima `ICD10`, `ICD9CM`, `KFA`, `LOINC`, `KPTL`. Pencarian Go menerima empat sistem pertama. Satu saran per pasangan butir dan sistem. `confidence` dapat NULL atau dalam 0–1. State AI `saran`, `terisi`, `kosong`. State Go juga memuat `dipilih_dokter`. |
| Alasan kode | Vue merender `dugaan_tidak_dikodekan`, `dinegasi_tidak_dikodekan`, `direncanakan_tidak_dikodekan`, `bukan_diagnosis_dokter`, `llm_tidak_ada_yang_cocok`, `tidak_ada_kandidat`, `keyakinan_rendah`, `kandidat_mirip`, `bukan_peringkat_pertama`, `butir_ditandai`, `kode_tidak_ada_di_tabel`. |
| SOAP | `S`, `O`, `A`, `P`; `idx` unik dalam bagian per versi. `is_ai_suspicion` menghasilkan label Dugaan dan `flagged` menghasilkan Perlu dicek. `Tidak disebutkan` adalah pengisi bagian kosong dan memakai daftar bukti kosong. Trigger menolak pengiriman SOAP yang belum disetujui. |

## Selisih dengan prompt

- Vite, Makefile, `.env.example`, dan README FE memakai 5173. Port ini dipertahankan untuk orientasi. Docker Compose backend memakai 8090 dan 25432.
- `aiclient.Segment` memakai `idx` untuk respons transkripsi dan masukan analisis. `aiclient.Status` juga memuat `reachable`. Dua properti ini ikut diperiksa pada tes kontrak Fase 1.
- `field`, `missed.kind`, dan `codes.reason` berupa teks tanpa `CHECK` enum di migrasi 000003. Tes enum perlu membandingkan himpunan SQL yang memang ada dan membandingkan enum lain dengan sumber aplikasi.
- `ResultPanel.vue` menulis bahwa ekstraksi gagal dua kali. Spesifikasi AI meminta maksimum tiga percobaan. Teks pemberitahuan harus diselaraskan ketika jalur LLM nyata diuji.
- Seeder saat ini memakai tanggal hari ini di zona aplikasi untuk antrean dan sesi contoh. Skenario A–C tetap membutuhkan kunjungan demo tersendiri. Seed memuat kode contoh yang sudah ada di Go. Sumber terminologi AI kelak memakai tabel impor resmi, dengan fixture palsu terpisah untuk mode tiruan.
- Nama berkas yang dirujuk `BE-MEDVOICE/CLAUDE.md` (`ai-backend/api/app/ai_api.py`) berbeda dari struktur baru `app/main.py` dan `app/api/` dalam prompt. Kontrak HTTP berada di `aiclient.go`.

## Pertanyaan terbuka

- Untuk Fase 4, versi dan format empat tabel resmi perlu diberikan bersama informasi izin pemakaian. Pemilihan sumber ICD perlu mengikuti keputusan koder yang berwenang.
- Skenario demo meminta saran kode untuk beberapa pemeriksaan yang disebut sebagai rencana, sementara aturan pemetaan menahan semua butir `direncanakan`. Selama pengembangan gunakan aturan pemetaan eksplisit. Konfirmasi kasus penggunaan dengan koder sebelum demo klinis.
- Penanganan hasil STT dengan keyakinan rendah memerlukan rancangan metadata lintas HTTP. Go saat ini hanya meneruskan indeks, waktu, pembicara, dan teks ke `/analyze`.
- Fase 5 memerlukan pemeran, persetujuan pemeran, serta anotasi yang ditinjau dokter dan koder. Fase 8 memerlukan persetujuan mulai dan kredensial sandbox/integrasi.
