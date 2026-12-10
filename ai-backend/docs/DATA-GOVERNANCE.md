# Tata kelola data MedVoice

Lingkungan pengembangan hanya memakai percakapan sintetis dan role-play berlabel fiktif. Simpan bukti persetujuan pemeran dengan akses terbatas, terpisah dari fixture maupun laporan. Jalur produksi memerlukan keputusan fasilitas kesehatan tentang tujuan, akses, retensi, dan tanggung jawab setiap pihak sebelum menerima data pasien.

## Alur dan masa simpan

| Komponen | Data dan masa simpan saat ini |
| --- | --- |
| Browser | Vue mengumpulkan potongan audio dalam memori tab dan mengunggahnya ke Go. Token sesi disimpan di `sessionStorage`. Pilihan mikrofon, tema, dan opsi mengingat nama pengguna disimpan lokal sesuai setelan pengguna. |
| Go | Audio unggahan disimpan sementara sampai transkripsi selesai atau gagal. `KEEP_AUDIO=false` menjadi bawaan dan worker membersihkan direktori audio lama. Status penghapusan dicatat di audit. |
| Layanan AI | FFmpeg memakai direktori sementara privat selama satu transkripsi. Direktori dibersihkan saat fungsi selesai, termasuk pada jalur galat yang ditangani. Transkrip dikirim ke Ollama lokal dan hasil dikembalikan ke Go. Model yang diunduh untuk inferensi disimpan di disk. |
| PostgreSQL | Segmen transkrip dan identitas antrean mengikuti masa simpan fasilitas, dengan bawaan pengembangan 30 hari. Worker menghapus segmen yang lewat masa simpan dan memberi cap waktu penghapusan. Sesi, butir, kutipan dalam butir, SOAP, dan audit merupakan catatan terpisah dari tabel segmen. Retensi masing-masing, termasuk salinan cadangan, perlu ditetapkan sebelum pilot. |
| Pengiriman | Data yang disetujui dokter mengikuti adapter yang dikonfigurasi di Go. Pengembangan lokal memakai data fiktif dan adapter mock. Bawaan AI memakai loopback atau jaringan internal Compose, dengan Ollama cloud dinonaktifkan untuk tumpukan lokal yang diuji. |

Penghapusan direktori sementara diuji pada alur normal dan galat yang ditangani. Penghapusan setelah proses dipaksa berhenti, cakupan penghapusan salinan cadangan, dan kepatuhan retensi untuk semua artefak belum diverifikasi.

## Rujukan dan keputusan sebelum pilot

- **PP 33 Tahun 2026.** Peraturan pelaksanaan UU PDP mencakup pemrosesan, penilaian dampak, transfer, dan hak subjek data. Pasal 225 menetapkan keberlakuan enam bulan sejak diundangkan pada 16 Juli 2026. Fasilitas kesehatan perlu menetapkan pengendali dan prosesor, dasar pemrosesan, prosedur pemenuhan hak, serta penilaian dampak untuk alur pilot. [Salinan PP 33/2026](https://pemerintahdigital.id/assets/resources/PP33_2026-PeraturanPelaksanaanUU27_2022_PerlindunganDataPribadi.pdf)
- **Permenkes 24 Tahun 2022.** Pasal 16 mengatur pencatatan klinis dengan nama, waktu, dan tanda tangan tenaga kesehatan. Pasal 31 mengatur fungsi tanda tangan elektronik untuk verifikasi isi dan identitas, dan Pasal 21 mengatur interoperabilitas penyimpanan RME dengan platform Kementerian Kesehatan. Persetujuan di aplikasi sudah berupa alur tinjauan dokter. Verifikasi tanda tangan elektronik serta interoperabilitas SATUSEHAT memerlukan pengujian pilot. [Permenkes 24/2022](https://peraturan.go.id/files/bn829-2022.pdf)
- **KMK HK.01.07/MENKES/951/2026.** Pedoman memakai tujuan penggunaan untuk menilai fungsi AI. Ruang lingkup MedVoice adalah dokumentasi administratif dan saran kode untuk tinjauan manusia. Batas penggunaan mencakup larangan diagnosis mandiri, pemilihan terapi, skor risiko klinis, dan order otomatis. Klasifikasi resmi produk perlu dipastikan bersama penanggung jawab regulasi sebelum pilot. [Pedoman Kementerian Kesehatan](https://jdih.kemkes.go.id/storage/documents/pdfs/2026kepmenkes951.pdf)
