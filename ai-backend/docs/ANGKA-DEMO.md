# Angka yang boleh dan tidak boleh diucapkan saat demo

Versi: `demo-investor-v1`. Setiap angka di bawah berasal dari **skenario fiktif**, **suara sintesis (eSpeak TTS)**, dan **kunci jawaban draf yang belum ditinjau klinisi**. Belum ada uji pada suara manusia atau rekaman rumah sakit.

## Boleh diucapkan (dengan kondisinya)

| Kalimat | Sumber | Kondisi wajib disebut |
| --- | --- | --- |
| "Semua pemrosesan berjalan di laptop ini, tanpa internet." | Arsitektur: Vue, Go, PostgreSQL, layanan AI, Ollama di loopback; `ALLOW_REMOTE_LLM=false` | Tunjukkan dengan Wi-Fi mati. |
| "Setiap butir di catatan punya kalimat sumber yang bisa diklik." | Uji stabilitas: 0 kalimat SOAP tanpa bukti di seluruh percobaan | Pada skenario fiktif bersuara sintetis. |
| "Dugaan dokter tetap ditandai sebagai dugaan, bukan diagnosis." | Uji stabilitas: 0 kasus dugaan tampil sebagai diagnosis pasti | Pada skenario fiktif bersuara sintetis. |
| "Sebutan obat atau angka yang terlewat ditampilkan di panel Terlewat." | Uji stabilitas: probe Terlewat tertangkap di semua percobaan | Pada skenario fiktif bersuara sintetis. |
| "Angka yang tidak masuk akal, misalnya tensi 458, ditandai untuk dicek." | Validator `tanda_vital_di_luar_batas`, terlihat pada uji TTS | - |
| Hasil uji stabilitas skenario A dan B | [Laporan stabilitas v4](../eval/reports/2026-11-19-stabilitas-ab-v4.md) | "Pada 2 skenario fiktif dengan suara sintetis dan variasi kecepatan, nada, derau ruangan, serta satu/dua mikrofon". Sebut jumlah konfigurasi yang lulus 5/5 apa adanya. |
| Waktu proses | Laporan stabilitas v4 (layanan AI) dan Playwright (UI) | "Di laptop RTX 4060, untuk percakapan ±1–3 menit". Sebut angka nyata, bukan target. |

## Tidak boleh diucapkan

- Persentase akurasi umum ("akurasi 90%", "recall 81%"). Angka 30 kasus memakai kunci jawaban draf, suara sintetis, dan baru 6 kasus validation.
- "Hemat waktu dokter X menit" atau klaim produktivitas apa pun. Belum diukur.
- "Sudah diuji di rumah sakit", "sudah diuji dokter", atau "aman secara klinis".
- Angka WER/STT sebagai akurasi pengenalan suara manusia. Angka STT berasal dari suara eSpeak.
- Kode ICD/KFA/LOINC sebagai kode resmi. Terminologi masih fixture `FAKE-`.
- Skenario C. Belum ditinjau dokter.

## Angka internal (untuk tim, bukan untuk panggung)

| Metrik | Baseline v1 | Versi demo | Catatan |
| --- | --- | --- | --- |
| Recall butir ternormalisasi, validation (6 kasus, teks referensi) | 0,458 | 0,813 | Kunci draf belum ditinjau |
| Presisi butir ternormalisasi, validation | 0,145 | 0,260 | Model masih mengeluarkan banyak butir tambahan |
| Recall angka STT (6 kasus validation, eSpeak) | turbo 0,62 | large-v3 1,00 | 34 token angka |
| Recall negasi STT | turbo 0,90 | large-v3 1,00 | 129 token |
