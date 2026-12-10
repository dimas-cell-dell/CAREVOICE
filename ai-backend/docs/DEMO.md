# Demo MedVoice lokal

Gunakan lingkungan dan pasien fiktif. Tumpukan demo memakai adapter SIMRS internal untuk antrean, review, audit, dan pengiriman simulasi. Persiapan Docker, direktori model, dan opsi tanpa internet dijelaskan di [panduan deployment](DEPLOY.md).

## Skenario A

1. Masuk sebagai dokter seed dan buka Ahmad Fauzi (fiktif) dari antrean. Catat persetujuan sebelum membuka mikrofon.
2. Mulai merekam percakapan kontrol. Transkrip sementara tampil ketika layanan pratinjau siap. Satu mikrofon memakai label `Suara`. Dua kanal memakai label `Dokter` dan `Pasien`.
3. Pilih **Selesai & Proses**. Periksa status review, buka item klinis, dan klik sumbernya. Periksa `Terlewat` serta saran kode berawalan `FAKE-`. Panel Terlewat hanya muncul bila ada sebutan yang terdeteksi belum tercakup.
4. Buka SOAP dan sunting satu kalimat. Tinjau bagian bertanda `Perlu dicek`, lalu centang pernyataan selesai meninjau. Pilih **Setujui & Kirim ke SIMRS** dan konfirmasi.
5. Pada **Lihat catatan**, buka **Jejak Sesi** dan periksa entri sunting, persetujuan, dan pengiriman.

## Latihan dan rekaman cadangan

```powershell
Set-Location e2e
npm ci
$env:MEDVOICE_DEMO_ORIGIN = 'http://localhost:5189'
$env:MEDVOICE_FAKE_MIC_WAV = '<WAV fiktif skenario A>'
$env:MEDVOICE_RECORD_SECONDS = '66'
$env:MEDVOICE_SAVE_VIDEO = '1'
npm test
```

Contoh di atas memakai port demo native. Demo Compose memakai port 5188. Tes membutuhkan browser Playwright yang telah tersedia atau `MEDVOICE_BROWSER_CHANNEL=msedge` untuk Edge lokal. Video browser tersimpan di `e2e/test-results`. Latihan memerlukan rekaman yang memuat sebutan Terlewat dan sedikitnya satu kode fixture. Jika sesi dari antrean sudah dikirim, tetapkan `MEDVOICE_FIXTURE_NO_RAWAT` ke nomor rawat fiktif A untuk mengulang lewat Sesi Manual. Tiga latihan native lulus dengan WAV fiktif berdurasi 64 detik yang sama. Video latihan pertama tersedia di `.local/demo-backup-native-fiktif.webm` pada mesin demo. Hasil audio fiktif lima menit menunjukkan latensi masih melampaui target 90 detik. [Kartu model](MODEL-CARD.md)

Skenario B menekankan persetujuan wali, satu mikrofon, dan penunjang yang masih direncanakan. Skenario C berisi kontrol saraf fiktif dan memerlukan tinjauan dokter sebelum dipakai. Riwayat lulus dan gagal serta kesiapan video dicatat pada [progres](PROGRESS.md).

## Demo investor (versi `demo-investor-v1`)

> Semua angka di bawah berasal dari skenario fiktif dan **suara sintesis TTS**. Belum ada uji pada suara manusia. Angka yang boleh diucapkan ada di [ANGKA-DEMO.md](ANGKA-DEMO.md).

**Skenario.** Demo memakai **A dan B saja**. C belum ditinjau dokter dan hanya dipakai sebagai data uji internal.

**Konfigurasi model** (ADR 012): Whisper `large-v3` (bukan turbo; recall angka 0,97 vs 0,62 pada uji TTS), Qwen `qwen2.5:7b-instruct-q4_K_M`, `EXTRACT_PROMPT=v1` (v2 ditolak, ADR 011), `ANALYSIS_BUDGET_SECONDS=300`. `scripts/demo-up-native.ps1` sudah memakai nilai ini.

### Persiapan di laptop demo (H-1 dan pagi hari H)

1. Tutup aplikasi yang memakai GPU (Blender, game, browser dengan banyak tab video). Qwen membutuhkan ±5 GB dari 8 GB VRAM; bila VRAM kurang, Ollama memindahkan sebagian model ke CPU dan analisis melambat beberapa kali lipat. Periksa dengan `nvidia-smi` bahwa pemakaian awal < 2 GB.
2. Matikan Wi-Fi bila ingin menunjukkan bahwa data tidak keluar dari laptop. Seluruh jalur (Vue, Go, PostgreSQL, AI, Ollama) berjalan di loopback.
3. Jalankan `scripts/demo-up-native.ps1 -RuntimeRoot D:\MedVoice-Tools`. Skrip menunggu warmup: Qwen dimuat lalu dilepas (bobot masuk cache berkas) dan Whisper dimuat. Jangan memakai `-SkipWarmup` saat demo.
4. Lakukan satu sesi latihan penuh dengan pasien A melalui Sesi Manual sebelum penonton datang. Sesi pertama setelah laptop menyala selalu lebih lambat.

### Uji suara sendiri (wajib sekali sebelum hari H)

Belum ada rekaman manusia dalam evaluasi. Sebelum demo, dua pemeran sebaiknya memerankan skenario A sekali lewat mikrofon demo dan memeriksa:

- angka tekanan darah, nadi, berat, HbA1c, gula darah puasa muncul benar di Info Klinis;
- alergi amoksisilin, amlodipin 10 mg, dan metformin 500 mg muncul sebagai butir;
- "kemungkinan neuropati diabetik" tampil berlabel Dugaan, bukan diagnosis pasti;
- klik sumber menyorot kalimat yang benar.

Bila ada angka salah dengar, ucapkan angka lebih pelan dan utuh ("seratus lima puluh delapan per sembilan puluh enam"). Validator menandai tekanan darah di luar batas fisiologis sebagai "Perlu dicek", sehingga salah dengar tidak lolos diam-diam.

### Mikrofon

Pada uji TTS, audio **dua kanal** (mikrofon dokter dan pasien terpisah) lebih andal untuk skenario A. Dengan satu mikrofon (audio campuran), Whisper salah dengar "158" menjadi "458" pada suara sintesis; validator menandainya di luar batas. Bila tersedia, pakai dua mikrofon atau mikrofon stereo untuk skenario A.

### Rencana B

| Masalah saat demo | Tindakan |
| --- | --- |
| Analisis lebih dari ±2 menit | Lanjutkan narasi (lihat bawah). Batas 300 detik membuat sistem jatuh ke pengisian manual, tidak menggantung. |
| Analisis jatuh ke pengisian manual | Tunjukkan bahwa dokter tetap dapat menulis SOAP dan audit tetap tercatat, lalu putar video cadangan. |
| Mikrofon atau browser bermasalah | Putar `.local/demo-backup-*.webm` (rekaman versi beku). |
| Laptop lambat/panas | Gunakan WAV cadangan A/B lewat Sesi Manual dengan Playwright, atau video cadangan. |

### Naskah presenter untuk jeda tunggu

Waktu tunggu diukur dari klik "Selesai" sampai layar review (lihat ANGKA-DEMO.md). Isi jeda dengan:

> "Sekarang seluruh pemrosesan berjalan di laptop ini, tanpa internet. Pertama suara diubah menjadi teks, lalu model bahasa lokal memilih kalimat yang menjadi bukti setiap butir. Setiap butir yang tidak didukung kalimat sumber ditandai untuk dicek dokter, bukan disembunyikan."
