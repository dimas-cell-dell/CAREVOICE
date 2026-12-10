# Stabilitas skenario demo — stabilitas-ab-v5

> Label: **suara sintesis TTS; skenario fiktif**. STT `large-v3`, LLM qwen2.5:7b-instruct-q4_K_M@845dbda0ea48, prompt 250a55c417e4.

Waktu di bawah diukur dari unggah audio sampai hasil analisis kembali di layanan AI. Waktu UI (klik Selesai sampai layar review) diukur terpisah lewat Playwright.

| Konfigurasi | Lulus | Jangkar gagal | Probe terlewat | SOAP tanpa bukti | Dugaan jadi pasti | p50 (s) | p95 (s) |
| --- | --- | --- | --- | --- | --- | --- | --- |
| A-fiktif/dasar/campuran | 0/5 | tanda_vital:158 | 0 | 0 | 0 | 118.8 | 164.6 |
| A-fiktif/dasar/dua_kanal | 5/5 | - | 0 | 0 | 0 | 216.0 | 271.2 |
| A-fiktif/tempo090-nada-2/dua_kanal | 5/5 | - | 0 | 0 | 0 | 143.8 | 219.3 |
| A-fiktif/tempo110-nada+2/dua_kanal | 5/5 | - | 0 | 0 | 0 | 138.7 | 201.1 |
| A-fiktif/derau-snr20/dua_kanal | 0/5 | alergi:amoksisilin | 0 | 0 | 0 | 157.8 | 406.5 |
| A-fiktif/derau-snr10/dua_kanal | 5/5 | - | 0 | 0 | 0 | 184.7 | 389.0 |
| B-fiktif/dasar/campuran | 5/5 | - | 0 | 0 | 0 | 172.5 | 175.6 |
| B-fiktif/dasar/dua_kanal | 5/5 | - | 0 | 0 | 0 | 155.5 | 183.2 |
| B-fiktif/tempo090-nada-2/campuran | 0/5 | keluhan_utama:demam | 0 | 0 | 0 | 210.4 | 254.5 |
| B-fiktif/tempo110-nada+2/campuran | 0/5 | keluhan_utama:demam | 0 | 0 | 0 | 153.4 | 172.0 |
| B-fiktif/derau-snr20/campuran | 5/5 | - | 0 | 0 | 0 | 182.8 | 208.9 |
| B-fiktif/derau-snr10/campuran | 0/5 | keluhan_utama:demam | 0 | 0 | 0 | 204.6 | 212.8 |
