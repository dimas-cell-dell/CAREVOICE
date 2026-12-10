# Stabilitas skenario demo — stabilitas-ab-v1

> Label: **suara sintesis TTS; skenario fiktif**. STT `large-v3`, LLM qwen2.5:7b-instruct-q4_K_M@845dbda0ea48, prompt 250a55c417e4.

Waktu di bawah diukur dari unggah audio sampai hasil analisis kembali di layanan AI. Waktu UI (klik Selesai sampai layar review) diukur terpisah lewat Playwright.

| Konfigurasi | Lulus | Jangkar gagal | Probe terlewat | SOAP tanpa bukti | Dugaan jadi pasti | p50 (s) | p95 (s) |
| --- | --- | --- | --- | --- | --- | --- | --- |
| A-fiktif/dasar/campuran | 0/5 | tanda_vital:158 | 0 | 0 | 0 | 89.0 | 97.8 |
| A-fiktif/dasar/dua_kanal | 5/5 | - | 0 | 0 | 0 | 106.7 | 117.9 |
| A-fiktif/tempo090-nada-2/dua_kanal | 5/5 | - | 0 | 0 | 0 | 98.0 | 107.2 |
| A-fiktif/tempo110-nada+2/dua_kanal | 5/5 | - | 0 | 0 | 0 | 83.5 | 83.9 |
| A-fiktif/derau-snr20/dua_kanal | 0/5 | alergi:amoksisilin | 0 | 0 | 0 | 81.3 | 82.5 |
| A-fiktif/derau-snr10/dua_kanal | 5/5 | - | 0 | 0 | 0 | 88.7 | 89.5 |
| B-fiktif/dasar/campuran | 5/5 | - | 0 | 0 | 0 | 43.8 | 44.7 |
| B-fiktif/dasar/dua_kanal | 5/5 | - | 0 | 0 | 0 | 40.2 | 40.6 |
| B-fiktif/tempo090-nada-2/campuran | 0/5 | keluhan_utama:demam | 0 | 0 | 0 | 47.1 | 48.4 |
| B-fiktif/tempo110-nada+2/campuran | 0/5 | keluhan_utama:demam | 0 | 0 | 0 | 43.5 | 43.9 |
| B-fiktif/derau-snr20/campuran | 0/5 | penunjang:darah lengkap | 0 | 0 | 0 | 42.4 | 42.6 |
| B-fiktif/derau-snr10/campuran | 0/5 | keluhan_utama:demam | 0 | 0 | 0 | 43.8 | 44.3 |
