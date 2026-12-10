# Stabilitas skenario demo — saring2-split

> Label: **suara sintesis TTS; skenario fiktif**. STT `large-v3`, LLM qwen2.5:7b-instruct-q4_K_M@845dbda0ea48, prompt 250a55c417e4.

Waktu di bawah diukur dari unggah audio sampai hasil analisis kembali di layanan AI. Waktu UI (klik Selesai sampai layar review) diukur terpisah lewat Playwright.

| Konfigurasi | Lulus | Jangkar gagal | Probe terlewat | SOAP tanpa bukti | Dugaan jadi pasti | p50 (s) | p95 (s) |
| --- | --- | --- | --- | --- | --- | --- | --- |
| B-fiktif/derau-snr20/campuran | 1/1 | - | 0 | 0 | 0 | 57.1 | 57.1 |
| B-fiktif/derau-snr10/campuran | 0/1 | keluhan_utama:demam | 0 | 0 | 0 | 49.9 | 49.9 |
