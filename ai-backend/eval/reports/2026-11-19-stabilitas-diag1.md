# Stabilitas skenario demo — stabilitas-diag1

> Label: **suara sintesis TTS; skenario fiktif**. STT `large-v3`, LLM qwen2.5:7b-instruct-q4_K_M@845dbda0ea48, prompt 250a55c417e4.

Waktu di bawah diukur dari unggah audio sampai hasil analisis kembali di layanan AI. Waktu UI (klik Selesai sampai layar review) diukur terpisah lewat Playwright.

| Konfigurasi | Lulus | Jangkar gagal | Probe terlewat | SOAP tanpa bukti | Dugaan jadi pasti | p50 (s) | p95 (s) |
| --- | --- | --- | --- | --- | --- | --- | --- |
| A-fiktif/dasar/campuran | 0/1 | tanda_vital:158 | 0 | 0 | 0 | 100.4 | 100.4 |
| A-fiktif/dasar/dua_kanal | 1/1 | - | 0 | 0 | 0 | 108.9 | 108.9 |
| B-fiktif/dasar/campuran | 1/1 | - | 0 | 0 | 0 | 43.8 | 43.8 |
| B-fiktif/dasar/dua_kanal | 1/1 | - | 0 | 0 | 0 | 39.9 | 39.9 |
