# Diagnosis audio A (P1.2)

> Label: **suara sintesis TTS; acuan draf 5 butir, belum ditinjau klinisi**.

Sumber: observasi 18 November (`.local/preflight/observed-fiktif.json`, WAV `roleplay-a-fiktif-5m.wav` 300 detik, Whisper large-v3, Qwen `845dbda0ea48`, prompt hash lama). Observasi dinilai ulang dengan metrik ternormalisasi (ADR 009).

## Penyebab per butir acuan

Kategori: **(a)** STT, **(b)** ekstraksi atau pemilihan kutipan, **(c)** metrik terlalu ketat.

| Butir acuan | Transkrip STT di sekitarnya | Kutipan yang dipilih model | Putusan validator | Penyebab |
| --- | --- | --- | --- | --- |
| Kepala sering pusing di belakang (keluhan utama) | "Kepala saya sering pusing di belakang, terutama pagi hari." | Kalimat yang sama | diterima | **(c)** teks model lebih panjang sehingga `ratio` < 90. Cocok pada metrik ternormalisasi. |
| Tensinya 158 per 96 (tanda vital) | "Baik, saya periksa dulu ya. Tensinya 158 per 96, nadi 84 kali per menit." | "Baik, saya periksa dulu ya" | ditandai: `angka_tidak_didukung`, `teks_tidak_didukung` | **(b)** model menunjuk kalimat sebelum angka. |
| Gatal-gatal setelah minum amoksisilin (alergi) | "Ada alergi obat, pak? Ada, dok. Dulu **datal-datal** setelah minum amoksisilin." | "Ada alergi obat, pak? Ada, dok" | ditandai: `teks_tidak_didukung` | **(a)** STT "datal-datal" + **(b)** kutipan gabungan tanya-jawab hanya memuat kalimat jawaban pertama. |
| Amlodipin 10 miligram satu kali sehari pagi (obat) | "Amlodipin saya naikkan jadi 10 miligram 1 kali sehari pagi." | Kalimat yang sama | ditandai: `pembicara_tidak_sesuai` (audio campuran) | **(c)** "satu" vs "1" dan teks lebih panjang. Cocok pada metrik ternormalisasi. |
| HbA1c 8,2 persen (penunjang) | "Hasil lab minggu lalu, HbA1c 8,2 **person**, gula darah puasa 162." | Tidak ada butir HbA1c | - | **(a)** STT "person" + **(b)** omisi. |

Metrik observasi lama: recall ketat 0/5, recall ternormalisasi 2/5 (0,4), WER 4,28%, WER ternormalisasi 2,43%.

## SOAP "kosong"

Laporan 18 November menulis `"soap": []` pada contoh kegagalan. Itu daftar kalimat SOAP yang tidak didukung, bukan isi SOAP. Observasi memuat 25 kalimat SOAP dan 0 tanpa bukti (`soap_unsupported_auto = 0.0`). Tidak ada bug pipeline atau `capture_local` di bagian ini.

## Perbaikan dan tes regresi

| Masalah | Perbaikan | Tes |
| --- | --- | --- |
| Kutipan menunjuk kalimat sebelumnya | Penjangkaran ulang ke kutipan lain di jendela yang sama bila kutipan pilihan tidak mendukung butir (`f0dfe4c`) | `test_bp_quote_points_to_answer` |
| Fakta di kalimat jawaban kedua | Sama | `test_allergy_fact_in_second_answer_sentence` |
| Negasi lintas giliran | Sudah benar; dijaga | `test_negation_across_turns` |
| Angka lisan | `normalize_spoken` di `/transcribe` dan awal `/analyze` (`29628f5`) | `tests/test_numbers.py` |
| Satuan "person"/"persen" dari STT | Belum; termasuk perluasan hotword P3.1 | - |

## Sesudah perbaikan

Bagian ini diisi dari pengukuran ulang dengan kode baru dan konfigurasi demo (`large-v3`). Lihat bagian "Sesudah" di bawah.
