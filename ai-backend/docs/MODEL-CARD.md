# Kartu model MedVoice

Status pengembangan fiktif pada 18 November 2026. MedVoice menyusun draf dokumentasi yang ditinjau dokter. Penggunaan untuk diagnosis, keputusan terapi, skor risiko, dan order otomatis berada di luar tujuan produk.

| Tahap | Versi yang diuji | Bukti pengembangan |
| --- | --- | --- |
| Transkripsi | Whisper large-v3-turbo `e76620f83d5f` dan large-v3 `69f74147e333` melalui faster-whisper 1.2.1 | Pada satu WAV sintetis 300 detik, turbo menghasilkan WER 16,04% dan CER 12,50% dalam 106,212 detik. Large-v3 menghasilkan WER 4,28% dan CER 1,91% dalam 90,430 detik. VRAM puncak perangkat masing-masing 3.502 dan 4.831 MiB. [Laporan STT](../eval/reports/2026-11-18-stt.md) |
| Analisis | Qwen2.5 7B Instruct Q4_K_M `845dbda0ea48` melalui Ollama 0.40.16, hash prompt `250a55c417e44449d97aa71b6d00979e457b348d703a86703e3eacb46ca0daa6` | Uji A–C mendapat 19, 11, dan 7 kalimat SOAP dengan bukti. Dua belas jangkar dan tiga probe `Terlewat` lulus. Waktu tiap analisis 45,912, 29,634, dan 26,141 detik. Skenario C masih draf. [Laporan analisis](../eval/reports/2026-11-18-analysis-percobaan-5.json) |
| Subjektif per periode (Desember 2026) | Aturan deterministik `app/core/subjective.py`, tanpa model | Set referensi fiktif: validation periode 0,929, polaritas 0,893, halusinasi 0. [Laporan subjektif](../eval/reports/2026-12-11-subjektif-train-validation.md) |
| Ringkasan transkrip (Desember 2026) | LLM lokal yang sama dengan analisis, prompt `summary_v1` | Hanya penjaga fakta dan jalur gagal yang diuji dengan provider tiruan; mutu dengan model nyata belum diukur. |
| Terminologi | SQLite/FTS5 dengan `fixture-trigram-v1` | Top-1 dan top-5 100% pada 14 contoh terminologi fiktif. Jalur embedding dan pemeringkatan dengan tabel resmi belum diukur. [Laporan terminologi](../eval/reports/2026-11-18-terminologi-fiktif.json) |

Sejak revisi Desember 2026, transkrip final memakai `large-v3` sebagai bawaan; turbo hanya opsi untuk pratinjau langsung yang tidak masuk catatan (ADR 014). Prompt Whisper v2 dan parameter decoding/VAD baru belum dievaluasi di GPU sehingga bawaannya tetap perilaku lama. Ringkasan transkrip berlabel "belum diverifikasi" dan tidak dikirim ke SIMRS.

Kegagalan selama pengembangan mencakup timeout analisis, kutipan yang tidak ditemukan, status negasi keliru, dan dua obat yang digabung dalam satu butir. Kutipan dipilih dari transkrip, putusan validator melekat pada setiap butir, dan SOAP menyimpan tautan sumber. Jejak kegagalan dan perubahan tersedia pada laporan percobaan. [Progres](PROGRESS.md)

Angka ini berasal dari simulasi tanpa pasien dan belum mencakup distribusi logat, kebisingan, maupun kondisi perekaman nyata. Pada analisis teks fiktif A–C, Qwen memenuhi 12 dari 12 jangkar dan Llama 3.1 8B Instruct Q4_K_M `46e0c10c039e` memenuhi 8 dari 12. Qwen dipertahankan untuk demo lokal. [Perbandingan LLM](../eval/reports/2026-11-18-perbandingan-llm-fiktif.md)

Bukti saat ini juga belum memenuhi target awal 90 detik untuk transkripsi dan analisis rekaman lima menit. Evaluasi pada 30 role-play dengan persetujuan dan peninjau, kalibrasi confidence, serta ambang mutu klinis masih terbuka. Laporan fixture CPU dipakai untuk mendeteksi regresi kode. [Laporan gerbang CPU](../eval/reports/2026-11-18-eval-fixture-cpu.md)
