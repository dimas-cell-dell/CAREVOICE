# Perbandingan LLM pada transkrip fiktif

Kedua model dijalankan secara lokal dengan Ollama 0.40.16 pada mesin RTX 4060. Transkrip A–C, pemeriksaan jangkar, validator, dan hash prompt `250a55c417e4` sama. Pengukuran berlangsung pada sesi terpisah. Angka ini mencakup durasi permintaan analisis, termasuk pemuatan model ketika diperlukan.

| Skenario | Qwen2.5 7B, jangkar | Qwen, detik | Llama 3.1 8B, jangkar | Llama, detik |
| --- | --- | ---: | --- | ---: |
| A | 4/4 | 45,912 | 3/4 | 159,652 |
| B | 4/4 | 29,634 | 1/4 | 127,619 |
| C | 4/4 | 26,141 | 4/4 | 59,338 |
| Total | 12/12 | 101,687 | 8/12 | 346,609 |

Keduanya mempertahankan tautan SOAP yang lolos pemeriksaan otomatis dan menangkap 3/3 probe Terlewat. Llama tidak menghasilkan jangkar tekanan darah pada A. Pada B, hanya jangkar demam yang lolos. Suhu dan parasetamol menghasilkan butir yang ditandai validator, sedangkan darah lengkap dipetakan ke bidang yang keliru. Qwen dipertahankan sebagai bawaan demo lokal berdasarkan jumlah jangkar dan waktu analisis pada data ini.

Pengukuran atas satu audio fiktif 300 detik tetap menunjukkan pencocokan ketat 0/5 dan waktu STT serta analisis sekitar 180 detik. Evaluasi pada rekaman role-play yang ditinjau dokter dan koder belum tersedia. [Laporan audio](2026-11-18-eval-a-audio-fiktif.md)

Sumber pengukuran [Qwen `845dbda0ea48`](2026-11-18-analysis-percobaan-5.json) dan [Llama `46e0c10c039e`](2026-11-18-analysis-llama31-fiktif.json). Informasi model [Qwen2.5 7B Instruct](https://ollama.com/library/qwen2.5:7b-instruct-q4_K_M) dan [Llama 3.1 8B Instruct](https://ollama.com/library/llama3.1:8b-instruct-q4_K_M).
