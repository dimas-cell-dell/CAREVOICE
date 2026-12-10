# Stabilitas skenario demo — stabilitas-ab-v3

> Label: **suara sintesis TTS; skenario fiktif**. STT `large-v3`, LLM qwen2.5:7b-instruct-q4_K_M@845dbda0ea48, prompt 250a55c417e4.

Waktu di bawah diukur dari unggah audio sampai hasil analisis kembali di layanan AI. Waktu UI (klik Selesai sampai layar review) diukur terpisah lewat Playwright.

| Konfigurasi | Lulus | Jangkar gagal | Probe terlewat | SOAP tanpa bukti | Dugaan jadi pasti | p50 (s) | p95 (s) |
| --- | --- | --- | --- | --- | --- | --- | --- |
| A-fiktif/dasar/campuran | 5/5 | - | 0 | 0 | 0 | 96.6 | 105.8 |
| A-fiktif/dasar/dua_kanal | 5/5 | - | 0 | 0 | 0 | 115.7 | 121.7 |
| A-fiktif/tempo090-nada-2/dua_kanal | 0/5 | tanda_vital:158 | 0 | 0 | 0 | 116.7 | 123.8 |
| A-fiktif/tempo110-nada+2/dua_kanal | 5/5 | - | 0 | 0 | 0 | 134.3 | 143.9 |
| A-fiktif/derau-snr20/dua_kanal | 5/5 | - | 0 | 0 | 0 | 113.5 | 121.4 |
| A-fiktif/derau-snr10/dua_kanal | 5/5 | - | 0 | 0 | 0 | 126.8 | 127.5 |
| B-fiktif/dasar/campuran | 5/5 | - | 0 | 0 | 0 | 61.9 | 64.3 |
| B-fiktif/dasar/dua_kanal | 5/5 | - | 0 | 0 | 0 | 63.9 | 66.1 |
| B-fiktif/tempo090-nada-2/campuran | 0/5 | keluhan_utama:demam | 0 | 0 | 0 | 68.2 | 152.7 |
| B-fiktif/tempo110-nada+2/campuran | 5/5 | - | 0 | 0 | 0 | 57.2 | 138.4 |
| B-fiktif/derau-snr20/campuran | 5/5 | - | 0 | 0 | 0 | 67.5 | 70.7 |
| B-fiktif/derau-snr10/campuran | 0/5 | keluhan_utama:demam | 0 | 0 | 0 | 65.4 | 75.9 |
