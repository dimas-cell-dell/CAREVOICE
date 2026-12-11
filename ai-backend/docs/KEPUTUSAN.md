# Keputusan teknis

## ADR 001 — Isolasi stack pengembangan MedVoice Frontier

**Konteks.** Mesin sudah menjalankan project `medvoice-go` pada port 8090 dan 25432. Port 5173 dan 8000 juga terpakai. Docker Desktop mempunyai beberapa project aktif, sehingga pengujian baseline memerlukan volume dan nama image sendiri.

**Pilihan.** Jalankan Compose dari clone ini dengan project `medvoice-frontier`, image aplikasi `medvoice-frontier-server`, API 28090, PostgreSQL 26432, dan Vite 5183. Siapkan target AI 28000 untuk fase berikutnya. Konfigurasi mesin berada di `.env` serta override Compose di direktori `.local/` yang diabaikan Git. Gunakan endpoint `docker_engine_linux` ketika konteks `desktop-linux` tidak merespons.

**Alasan.** Sesi seed dan migrasi dapat dijalankan pada database baru yang terisolasi. Endpoint Docker alternatif mengembalikan daftar container aktif tanpa memerlukan restart engine.

**Konsekuensi.** URL verifikasi dan perintah Compose pada mesin ini memakai pengaturan lokal. Penggunaan port pengganti dicatat bersama status verifikasi di `PROGRESS.md`.

## ADR 002 — Fallback Go di host untuk orientasi

**Konteks.** Build Docker untuk Go gagal mengambil manifest `golang:1.27-alpine` karena koneksi ke proxy internal Docker `192.168.65.1:3128` habis waktu. PostgreSQL 16 tersedia dari image lokal.

**Pilihan.** Gunakan opsi kedua README BE untuk verifikasi orientasi jika build image terhalang. Jalankan PostgreSQL melalui Compose dan gunakan Go 1.27 di host untuk migrasi, seed, dan server.

**Alasan.** Jalur ini menjalankan sumber yang sama dengan database Compose yang terisolasi dan memungkinkan pengujian login tanpa mengubah proxy global Docker.

**Konsekuensi.** Bukti verifikasi memakai dua cara menjalankan backend yang dilaporkan terpisah. Build image BE masih memerlukan jalur registry yang berfungsi.

## ADR 003 — Gunakan drive D untuk paket dan artefak pengembangan

**Konteks.** Pemasangan paket FE di drive C menemui `ENOSPC`. Drive D menyediakan ruang untuk cache kompilasi, dependensi, dan runtime GPU.

**Pilihan.** Simpan runtime portabel dan hasil build backend di `D:\MedVoice-Tools`. Untuk pemasangan FE, gunakan salinan `git archive` dari commit `1ee44a5` beserta konfigurasi pengembangan lokal pada drive yang sama.

**Alasan.** Kode tetap berasal dari kedua commit yang diminta, dan uji bisa dilanjutkan ketika drive C hampir penuh.

**Konsekuensi.** Salinan FE perlu diperbarui bila sumber di clone berubah. Runtime CUDA memerlukan direktori `bin` paket NVIDIA pada `PATH` proses pemakainya.

## ADR 004 — Pisahkan transkripsi nyata dan analisis tiruan

**Konteks.** Fase 2 menguji STT dengan audio fiktif. Analisis nyata mulai pada fase berikutnya. UI dan pipeline Go sudah mempunyai jalur pengisian manual.

**Pilihan.** `AI_PROVIDER=fake` menjalankan fixture deterministik. `AI_PROVIDER=local` membaca snapshot Whisper dari disk, mengembalikan transkrip nyata, dan menandai analisis untuk pengisian manual. Uji lokal memakai stack cadangan pada port UI 5184, API 28091, dan AI 28001.

**Alasan.** Tim dapat memeriksa transkrip nyata di UI sambil menjaga keluaran fixture tetap tersedia untuk pengujian kontrak. Snapshot terpisah memudahkan perbandingan turbo dan large-v3 dengan referensi yang sama.

**Konsekuensi.** Model dimuat secara lazy dan `/unload` melepas referensi pada model. Ukuran penyimpanan mengikuti bobot FP16 di disk, sementara CTranslate2 mengatur tipe komputasi saat memuat model. Unduhan memakai [kartu model turbo](https://huggingface.co/dropbox-dash/faster-whisper-large-v3-turbo) dan [kartu model large-v3](https://huggingface.co/Systran/faster-whisper-large-v3), keduanya berlabel MIT pada sumbernya.

## ADR 005 — Analisis dengan Ollama lokal dan penyusunan SOAP deterministik

**Konteks.** Transkripsi dan ekstraksi berbagi GPU RTX 4060 dengan memori sekitar 8 GiB. Draf klinis perlu menyertakan tautan ke bukti transkrip.

**Pilihan.** Gunakan Qwen2.5 7B Q4_K_M untuk verifikasi awal ekstraksi dengan skema JSON. Batasi koneksi ke origin lokal, atur suhu sampling ke nol, dan jadwalkan pelepasan STT sebelum ekstraksi. Penyusun SOAP memakai butir dan putusan validator untuk membentuk kalimat yang bertaut ke kutipan.

**Alasan.** Keluaran terstruktur mempermudah validasi dan jalur pengisian manual ketika respons tidak dapat dipakai. Pemisahan tahap model mengurangi tekanan memori dan memungkinkan pemeriksaan bukti secara deterministik.

**Konsekuensi.** Pemuatan ulang model ikut memengaruhi latensi dingin. Sinonim yang belum dicakup validator dapat memerlukan tinjauan. Pemilihan model untuk demo dilakukan setelah evaluasi lebih luas. [Skema keluaran Ollama](https://docs.ollama.com/capabilities/structured-outputs) dan [model Qwen2.5 7B Q4_K_M](https://ollama.com/library/qwen2.5:7b-instruct-q4_K_M).

## ADR 006 — Pilihan kutipan dari sumber

**Konteks.** Qwen mengubah kutipan dan memilih indeks terpisah. Validator menolak kutipan yang tidak ditemukan pada segmen terpilih.

**Pilihan.** Sediakan `quote_id` untuk setiap kalimat sumber dan pasangan pertanyaan dengan jawaban yang langsung mengikutinya. Layanan mengisi kutipan dan indeks dari identitas yang dipilih, lalu memvalidasi pernyataan. Potongan transkrip berisi maksimal sepuluh segmen dengan satu bagian tumpang tindih.

**Alasan.** Tautan sumber dapat dibuat melalui satu pilihan dan diuji ulang secara deterministik. Jendela pendek juga membatasi jumlah butir yang harus dihasilkan model dalam satu respons.

**Konsekuensi.** Model perlu memilih kutipan yang tepat dan tetap dapat mengabaikan fakta. Percobaan dengan versi prompt berbeda harus dicatat terpisah. Skenario A–C diperiksa kembali dengan satu hash prompt untuk penilaian akhir.

## ADR 007 — Pratinjau PCM dan LocalAgreement-2

**Konteks.** Go meneruskan PCM16LE dari AudioWorklet dan dua kanal maksimum. Pratinjau berbagi GPU dengan transkripsi penuh dan ekstraksi.

**Pilihan.** Paket PCM ditampung selama ucapan di memori. Buffer awal 600 ms memicu inferensi pertama. Inferensi berikutnya mempertahankan kata awal yang konsisten pada dua pemutaran. Setelah `end`, inferensi terakhir menyusun teks final dengan awalan stabil. Slot GPU dijaga sampai thread selesai. Batas buffer 15 detik sejalan dengan batas pekerjaan interaktif.

**Alasan.** Protokol dan kanal sesuai Go dan Vue yang sudah digunakan. Pemrosesan pratinjau memakai kontainer WAV di memori sehingga tidak menunggu penulisan audio ke disk.

**Konsekuensi.** Beban konkuren dapat membuat pratinjau sementara tidak tersedia. Rekaman penuh tetap mengikuti jalur MediaRecorder. Target partial 1,5 detik tercapai pada satu dari dua sampel sintetis awal. [Laporan kedua](../eval/reports/2026-11-18-live-turbo-percobaan-2.json)

## ADR 008 — Qwen2.5 7B sebagai pilihan demo lokal

**Konteks.** Pemilihan awal memakai jangkar yang sama pada A–C dan pemeriksaan bukti deterministik. Dataset dengan tinjauan klinis masih menunggu pengumpulan.

**Pilihan.** Pertahankan `qwen2.5:7b-instruct-q4_K_M` untuk demo lokal. Qwen memenuhi 12 dari 12 jangkar dalam total 101,687 detik. `llama3.1:8b-instruct-q4_K_M` memenuhi 8 dari 12 dalam 346,609 detik. Kedua model mencapai 3 dari 3 untuk probe Terlewat.

**Konsekuensi.** Pilihan ini berlaku untuk fixture dan pengembangan. Ini perlu ditinjau ulang setelah uji rekaman bertinjau, termasuk kesalahan kutipan, negasi, dan variasi bahasa. [Perbandingan LLM](../eval/reports/2026-11-18-perbandingan-llm-fiktif.md)

## ADR 009 — Kunci jawaban draf 30 kasus dan metrik ternormalisasi

**Konteks.** Program pelatihan akurasi membutuhkan angka sebelum/sesudah pada Dataset-MedVoice-30, tetapi belum ada dokter atau koder peninjau. Pencocokan ketat (`ratio ≥ 90`, kutipan substring) gagal pada butir yang benar karena angka lisan ("satu" vs "1"), panjang teks, dan atribusi penutur audio campuran. Pada audio A 18 November, 2 dari 5 kegagalan ketat ternyata berasal dari metrik.

**Pilihan.** `eval/datasets/gold30_draft.json` disusun dari naskah sebelum model dijalankan, dikunci dengan sha256 di `GOLD-CHANGELOG.md`, dan diberi label `draft_gold_unreviewed`. Metrik ketat tidak diubah. Di sampingnya ditambahkan `*_norm`: bidang dan status sama, `partial_ratio` bukti ≥ 85 dan `token_set_ratio` teks ≥ 80 setelah `normalize_spoken`, satu-ke-satu. Status dokter/pasien hanya dilonggarkan pada audio campuran dan dihitung pada `status_relaxed_norm`.

**Alasan.** Metrik ternormalisasi mengukur isi klinis yang benar tanpa menghapus jejak metrik ketat. Penguncian gold mencegah kunci jawaban mengikuti keluaran model.

**Konsekuensi.** Semua angka 30 kasus berlabel "draf, belum ditinjau klinisi; suara sintesis TTS". Aturan "berbagi segmen" pada prompt tidak dipakai karena gold tidak membawa indeks segmen. `omitted_mentions` dan kode kosong pada gold30 (lihat changelog).

## ADR 010 — Penjangkaran ulang kutipan dan aturan status/bidang deterministik

**Konteks.** Diagnosis baseline v1 (24 kasus, teks) menemukan 62 dari 108 butir terlewat disebabkan status atau bidang berbeda, bukan omisi. Pada audio A, Qwen memilih `quote_id` kalimat sebelum angka tekanan darah.

**Pilihan.** Bila kutipan pilihan model tidak mendukung butir, layanan memilih kutipan lain di jendela yang sama dengan alasan tak didukung paling sedikit. Validator menetapkan status dari penutur segmen (dua arah), `direncanakan` untuk bidang rencana dan kata rencana/dipertimbangkan, `dinegasi` untuk riwayat yang disangkal, serta memindahkan `tanda_vital` berisi nilai lab ke `penunjang` dan yang tanpa angka atau istilah vital ke `keluhan_lain`/`pemeriksaan_fisik`. Butir yang menegaskan nilai yang dikoreksi pembicara ditandai `nilai_dikoreksi`.

**Alasan.** Aturan ini berlaku umum (bukan per skenario), dapat diuji, dan tidak menambah fakta: bukti tetap verbatim dan hanya label yang dikoreksi.

**Konsekuensi.** Penjangkaran ulang dapat menautkan butir ke kalimat lain yang kebetulan memuat angka sama; risiko ini dibatasi pada jendela yang sama dan hanya bila kutipan asli tidak mendukung. Perubahan status/bidang tidak memakai kode alasan agar tidak menambah tanda palsu.

## ADR 011 — Prompt ekstraksi v2 ditolak; v1 tetap bawaan

**Konteks.** `extract_v2.md` (hash `7e9c0ecce89b`) menambah aturan koreksi, waktu pengukuran, aturan per spesialisasi, dan lima contoh fiktif di luar data evaluasi.

**Hasil.** Pada 24 kasus teks dengan kode yang sama, recall ternormalisasi train naik 0,654 → 0,673 tetapi validation turun 0,792 → 0,542. Penurunan terbesar pada keluhan utama. [v1](../eval/reports/2026-11-19-v2-validator-p1-teks.md) · [v2](../eval/reports/2026-11-19-v2-prompt2-teks.md)

**Pilihan.** Sesuai gerbang anti-hafalan, v2 ditolak. `EXTRACT_PROMPT=v1` tetap bawaan. v2 dipertahankan di repo untuk iterasi P3 dengan disiplin split yang sama.

**Konsekuensi.** Perbaikan sebelum titik beku berasal dari normalisasi angka, penjangkaran ulang, kamus, dan aturan validator, bukan dari prompt.

## ADR 012 — Demo memakai Whisper large-v3, bukan turbo

**Konteks.** Demo native sebelumnya memuat `large-v3-turbo`. Pilihan model STT untuk demo harus diputuskan dengan angka pada token klinis, bukan hanya WER total.

**Hasil.** `scripts/compare-stt.ps1` pada 6 kasus validation (audio campuran TTS eSpeak, 17,5 menit audio): turbo WER ternormalisasi 0,321, recall angka 0,62, negasi 0,90, faktor waktu 0,069; large-v3 WER 0,154, recall angka 0,97, negasi 1,00, faktor waktu 0,215. Split ini tidak memuat nama obat. [turbo](../eval/reports/2026-11-19-stt-large-v3-turbo.json) · [large-v3](../eval/reports/2026-11-19-stt-large-v3.json)

**Pilihan.** `scripts/demo-up-native.ps1` dan `compose.demo.yaml` memakai `large-v3`, `EXTRACT_PROMPT=v1`, dan `ANALYSIS_BUDGET_SECONDS=300` agar analisis yang macet jatuh ke pengisian manual dalam 5 menit.

**Konsekuensi.** Transkripsi ±0,22× durasi audio (±40 detik untuk 3 menit). Pratinjau langsung memakai model yang sama sehingga partial lebih lambat daripada turbo; pratinjau tidak memengaruhi isi catatan akhir. Angka berlaku untuk suara sintetis dan belum diuji pada suara manusia.

## ADR 013 — Perbaikan dari uji stabilitas A/B

**Konteks.** Stabilitas v1 (60 percobaan, large-v3, `2626837`): 6 dari 12 konfigurasi lulus 5/5. Semua kegagalan deterministik. [Laporan v1](../eval/reports/2026-11-19-stabilitas-ab-v1.md)

| Kegagalan | Penyebab | Keputusan |
| --- | --- | --- |
| B SNR 20: "cek darah lengkap … trombosit" ditolak | Validator membedakan "trombosit" dan "trombositnya" | Enklitik -nya/-ku diabaikan simetris pada perbandingan fakta (`0c4584d`). |
| A campuran: alergi ditulis "Ada, dok. Dulu gatal…" pada kutipan pendek | Sapaan "dok" dihitung fakta klinis sehingga jangkar ulang gagal | "dok" menjadi kata umum (`37fa0d0`). Kutipan tanya + jawaban utuh sempat ditambah lalu **dicabut** karena validation turun 0,813 → 0,771 (`98b8f06`). |
| A SNR 20 dua kanal: alergi hilang | VAD tidak memotong jeda pada kanal berderau; satu segmen menelan semua pertanyaan dokter sehingga urutan tanya-jawab rusak | Pemecahan kalimat dengan waktu interpolasi karakter dicoba (`84a971f`) lalu **ditolak**: pada kanal pasien yang bersih, Whisper menggabungkan beberapa jawaban beserta jedanya sehingga interpolasi menaruh jawaban alergi 60 dtk setelah pertanyaannya, dan A dua kanal dasar gagal (stabilitas v4). `STT_SPLIT_SENTENCES` tetap `false`. Batas yang diketahui: derau pada kanal yang diam dapat merusak urutan tanya-jawab dua kanal. |
| Pemecahan memakai `word_timestamps` | Mengubah decoding faster-whisper: pada A tempo 0,9 kalimat diagnosis hilang dan kalimat lain berulang (stabilitas v2 0/5) | **Ditolak.** Perbaikan "458" pada A campuran di v2 ternyata efek perubahan decoding, bukan perbaikan. |
| Segmen kembar berturut-turut | Pengulangan Whisper | Segmen final yang sama persis berturut-turut dibuang. |
| B tempo / SNR 10: "Demam" didengar "Memang" | STT pada suara eSpeak terdistorsi | Hotword "demam" sempat ditambah (`8bfaba4`), lalu **dicabut** (`86e2c66`): pada STT validation, tanpa "demam" WER 0,100 vs 0,115, angka 1,00 vs 0,94, negasi 1,00 vs 0,97. Dicatat sebagai batas suara sintetis. |
| Batas 10 segmen per jendela | Pemecahan kalimat membuat B 12 segmen sehingga dua panggilan LLM (analisis 22 → 30 dtk) | Batas 20 dicoba (`96912c5`): presisi validation 0,260 → 0,333 tetapi recall 0,813 → 0,771. **Ditolak**; batas tetap 10 dan B ±8 dtk lebih lambat. |
| Kesalahan satu angka berpindah varian | Setiap perubahan prompt Whisper menggeser varian TTS mana yang salah dengar "158" (v1: A campuran; v3: A tempo 0,9) | Tidak dikejar per varian. Validator menandai nilai di luar batas; uji suara manusia wajib sebelum mengklaim akurasi angka. |

**Konsekuensi.** Validation teks setelah perubahan validator: recall ternormalisasi 0,813, presisi 0,260 (sama dengan sebelum enklitik). Hasil stabilitas v3 dan STT ditambahkan di bawah.

## ADR 014 — STT final `large-v3`, turbo hanya untuk pratinjau

**Konteks.** ADR 012 memilih `large-v3` untuk demo, tetapi bawaan kode tetap turbo sehingga instalasi baru memakai model yang lebih buruk pada angka (recall 0,62 vs 0,97). Pratinjau langsung butuh latensi rendah, sedangkan isi catatan hanya berasal dari transkrip final.

**Pilihan.** `STT_MODEL` bawaan `large-v3`. Model pratinjau opsional (`STT_LIVE_MODEL`), dimuat di slot terpisah; label `large-v3` dengan jalur berisi "turbo" ditolak saat konfigurasi. Prompt Whisper v2 dan parameter decoding/VAD tersedia di balik pengaturan, bawaan tetap perilaku lama. Koreksi salah-dengar hanya untuk transkrip final dan hanya kata utuh; jarak-edit umum sengaja tidak dipakai karena berisiko mengubah istilah benar.

**Konsekuensi.** Transkripsi final ±0,22× durasi audio di GPU. Evaluasi GPU untuk prompt v2 dan parameter baru belum dijalankan; perubahan bawaan hanya boleh setelah validation tidak turun (gerbang anti-hafalan).

## ADR 015 — Ringkasan transkrip hanya-baca

**Konteks.** Dokter ingin gambaran cepat percakapan panjang tanpa membaca seluruh transkrip, tetapi ringkasan bebas berisiko memuat fakta yang tidak diucapkan.

**Pilihan.** Ringkasan disusun LLM lokal setelah ekstraksi, per potongan 5000 karakter lalu digabung. Setiap kalimat diperiksa: angka, satuan, nama obat, dan istilah klinis harus ada di transkrip; bila tidak, diminta ulang lalu jatuh ke status `gagal`. Ringkasan disimpan di transkrip (ikut retensi), tidak diaudit isinya, tidak dikirim ke SIMRS, ditampilkan hanya-baca dengan label "belum diverifikasi".

**Konsekuensi.** Menambah satu tahap LLM di dalam anggaran analisis yang sama. Mutu dengan model nyata belum diukur.

## ADR 016 — Subjektif per periode disusun deterministik

**Konteks.** Format rekam medis RS menuliskan S per periode ("3 Hari Sebelum Masuk Rumah Sakit", "Hari Masuk Rumah Sakit") dengan penanda (+)/(−). Opsi: LLM menulis ulang S dengan batasan, atau aturan deterministik di atas butir yang sudah divalidasi.

**Pilihan.** Deterministik. Periode diambil dari frasa waktu dalam teks butir, polaritas dari `status`, dan setiap kalimat membawa indeks butir buktinya. Tidak ada teks baru selain judul periode dan penanda, sehingga tidak ada jalur halusinasi baru. Mode LLM terkendali tidak dibuat.

**Konsekuensi.** Validation fiktif: periode 0,929, polaritas 0,893, halusinasi 0. Batas yang diketahui (temuan normal diberi (+), "Sekarang …" setelah riwayat) dicatat dan tidak disetel pada validation. Dokter dapat mengubah judul, urutan, dan isi blok sebelum menyetujui.

## ADR 017 — Jangkar periode per RS

**Konteks.** Poliklinik dan IGD tidak selalu memakai "Masuk Rumah Sakit" sebagai titik acuan.

**Pilihan.** `tenant.client.soap_period_anchor` (huruf dan spasi, 3–60 karakter, CHECK di DB, validasi di Go dan pydantic). Kosong = "Masuk Rumah Sakit". Go mengirimnya sebagai `admission_label`; bila gagal dibaca, Go memakai bawaan dan mencatat peringatan berisi metadata saja. Perubahan diaudit sebagai `admin.clinical_set` dengan nilai jangkar lama/baru (bukan data pasien).

**Konsekuensi.** Berlaku untuk analisis berikutnya; SOAP yang sudah ada tidak diubah.

## ADR 018 — S ke SIMRS sebagai teks per periode

**Konteks.** Adapter SIMRS menerima S sebagai daftar baris teks; skema terstruktur per periode belum disepakati dengan SIMRS mana pun.

**Pilihan.** Satu baris per periode: judul, baris baru, lalu paragraf kalimat-kalimatnya. Kalimat tanpa judul tetap satu per baris. Bentuk yang sama dipakai tombol Salin di layar review.

**Konsekuensi.** SIMRS lama tetap menerima teks biasa. Bila kelak dibutuhkan struktur, `period_label`/`period_order` sudah tersimpan per kalimat.