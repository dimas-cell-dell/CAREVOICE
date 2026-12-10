# Deployment lokal dan on-prem

Tumpukan demo mempunyai proyek `medvoice-demo` sendiri. Python memproses audio dan teks pada host GPU, Go mengelola sesi dan database, dan Vue memakai satu origin melalui proxy. Gunakan rekaman fiktif untuk pengembangan.

## Operasi demo lokal

Siapkan Docker Compose dengan NVIDIA Container Toolkit, snapshot Whisper lokal, cache model Ollama, dan indeks fixture SQLite. Simpan snapshot, cache, konfigurasi, dan database di penyimpanan host di luar Git. Buat indeks dengan perintah di [panduan terminologi](../terminology/README.md).

```powershell
./scripts/demo-up.ps1 -SttPath <snapshot-whisper> -OllamaPath <cache-ollama> -TerminologyPath .local/terminology-fiktif.sqlite
```

Flag `-Offline` memakai image yang sudah terbangun di host. `-ValidateOnly` memeriksa konfigurasi tanpa menjalankan kontainer. `./scripts/demo-reset.ps1 -ConfirmDatabaseReset` mengosongkan database pada proyek demo dan mengisi kunjungan fiktif A–C. Layanan UI menggunakan `http://localhost:5188/ui/` secara bawaan.

Mesin pengembangan Windows juga dapat memakai `./scripts/demo-up-native.ps1 -RuntimeRoot D:\MedVoice-Tools`. Jalur ini memakai runtime yang sudah disiapkan pada fase awal dan cluster PostgreSQL tersendiri di `demo-native`. UI bawaan `http://localhost:5189/ui/`. Data dan log tersimpan di direktori runtime pada host.

## Penempatan oleh tim rumah sakit

Untuk pilot, tetapkan lingkungan sandbox terpisah dan pilih lokasi penyimpanan data bersama penanggung jawab fasilitas. Tempatkan browser dan reverse proxy pada jaringan pelayanan, dengan hubungan terenkripsi ke Go. Batasi akses PostgreSQL pada Go serta operator backup. Batasi AI dan Ollama pada jaringan privat, dan pasang bobot model yang telah diverifikasi. Dokumentasikan lokasi, pemilik, dan jalur rotasi rahasia sebelum mengaktifkan adapter.

| Pemeriksaan | Bukti yang dibutuhkan sebelum pilot |
| --- | --- |
| GPU dan kapasitas | Pengukuran p50/p95 dengan beban konkuren dan model yang dipilih. Uji pemulihan dari kehabisan VRAM dan restart worker. |
| Jaringan | Diagram segmentasi, uji akses antar layanan, TLS, autentikasi, filter egress, dan inventaris origin yang disetujui. |
| Backup | Jadwal, retensi, enkripsi, hak akses, RPO/RTO, dan hasil restore ke instance terisolasi. |
| Audit | Bukti review, persetujuan, pengiriman, dan korelasi ID tanpa isi percakapan atau kredensial. |
| Penghapusan | Uji retensi segmen, kutipan, catatan, ekspor lokal, dan salinan cadangan secara terpisah sesuai kebijakan fasilitas. |

Penilaian tata kelola per komponen berada di [DATA-GOVERNANCE](DATA-GOVERNANCE.md) dan [paket pilot](PILOT.md).
