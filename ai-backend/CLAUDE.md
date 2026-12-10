# Panduan pengembangan ai-backend

- Go menangani tenant, otorisasi dokter, konsultasi, dan audit. Python menangani transkripsi, ekstraksi, validator, SOAP berbukti, dan terminologi.
- Gunakan `app/config.py` untuk konfigurasi lingkungan. Rahasia hanya berasal dari lingkungan atau `.env` lokal.
- Pertahankan kontrak HTTP dan WebSocket di `BE-MEDVOICE/internal/pkg/aiclient/aiclient.go`. Periksa perubahan enum terhadap migrasi Go dan komponen Vue.
- Log dan galat hanya memuat metadata operasional. Jangan merekam audio, kutipan, SOAP, kredensial, atau data pasien di log.
- Gunakan contoh fiktif di pengembangan. Simpan kode tiruan terpisah dari terminologi resmi.
- Gunakan bahasa Indonesia untuk dokumentasi dan komentar serta bahasa Inggris untuk identifier dan kode galat.
- Jalankan `make lint typecheck test`. Catat hasil dan batas verifikasi di `docs/PROGRESS.md`. Commit dan push memerlukan izin pemilik pekerjaan.
