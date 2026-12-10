# Validasi bukti dan SOAP

Ekstraktor memilih `quote_id` dari daftar kalimat sumber dalam jendela. Layanan mengisi kutipan verbatim dan indeks segmen berdasarkan pilihan itu. Pertanyaan dapat disajikan bersama jawaban yang langsung mengikutinya. Validator mencari kutipan pada segmen yang disebutkan. Ia menyamakan huruf, spasi, dan tanda baca. Untuk kutipan cukup panjang yang tidak persis, RapidFuzz memakai skor minimum 90 dan keselarasan minimal 90% panjang kandidat. Tautan hasil memakai potongan teks dari sumber yang cocok.

| Kode | Penanganan |
| --- | --- |
| `bukti_tidak_ditemukan` | Kutipan tidak cocok atau ada indeks segmen yang absen. Butir ditolak dan dikecualikan dari SOAP. |
| `bukti_hanya_pertanyaan` | Kutipan berakhir dengan pertanyaan dan belum memuat jawabannya. Butir diberi tanda dan dikecualikan dari SOAP. |
| `pembicara_tidak_sesuai` | Klaim dokter memakai bukti dari kanal pasien atau campuran. Butir diperlakukan sebagai laporan pasien dan diberi tanda. |
| `negasi_tidak_didukung` | Kutipan dan pernyataan berbeda pada penyangkalan konsep yang sama. Butir diberi tanda dan dikecualikan dari SOAP. |
| `status_negasi_dikoreksi` | Model memberi label negasi pada kalimat positif berbukti. Status dikoreksi berdasarkan pembicara atau penanda rencana dalam kutipan, dan butir diberi tanda untuk tinjauan. |
| `angka_tidak_didukung` | Angka dalam pernyataan atau dosis tidak cocok dengan kutipan. Butir diberi tanda dan dikecualikan dari SOAP. |
| `tanda_vital_di_luar_batas` | Angka memerlukan pemeriksaan transkripsi. Aturan awal menandai sistolik di atas 320, diastolik di bawah 20 atau di atas sistolik, suhu di luar 20–48, serta nadi di luar 10–350. |
| `nama_obat_tidak_didukung` | Nama tidak ditemukan dalam bukti. Butir diberi tanda dan dikecualikan dari SOAP. |
| `dosis_tidak_didukung` | Satuan, frekuensi, atau komponen dosis belum didukung kutipan setelah normalisasi. Butir diberi tanda dan dikecualikan dari SOAP. |
| `obat_belum_dikenal` | Nama ada di bukti, tetapi belum dikenal leksikon fiktif pengembangan. Pemeriksaan tabel resmi dilakukan setelah impor Fase 4. |
| `teks_tidak_didukung` | Istilah dalam kalimat ringkas tidak didukung kutipan setelah penyesuaian istilah terbatas. Butir diberi tanda dan dikecualikan dari SOAP. |
| `pernyataan_bertentangan` | Kutipan mengandung pernyataan positif dan negatif untuk konsep yang sama. Keduanya diberi tanda untuk tinjauan dokter. |

Batas tanda vital di atas merupakan pemeriksaan kualitas entri dan masih memerlukan persetujuan dokter untuk pemakaian pilot. Rentang pengukuran perangkat dapat bergantung pada kategori pasien dan gangguan pengukuran. [Manual NIBP ZOLL pada FDA](https://www.accessdata.fda.gov/cdrh_docs/pdf16/P160022C.pdf)

SOAP disusun secara deterministik dari butir yang memenuhi syarat. Kalimat berisi fakta merujuk ke indeks butir. Bagian kosong berisi `Tidak disebutkan`. Penunjang yang masih direncanakan masuk P. Asesmen yang dilaporkan pasien atau berisi dugaan yang diucapkan diberi tanda Dugaan untuk tinjauan dokter.

Leksikon omisi awal mendeteksi obat yang tercantum dalam fixture, angka dan satuan, tekanan darah, dan beberapa istilah pemeriksaan. Sebutan dianggap tercakup jika tampil pada bukti dan isi butir yang menggunakan bukti tersebut. Pemetaan terminologi resmi serta kalibrasi ranah dan ambang mutu berada pada fase berikutnya.

`low_quality` ditandai jika transkrip berisi kurang dari 12 kata, ekstraksi menghasilkan kurang dari dua butir, atau lebih dari sepertiga butir ditolak. Kontrak Go saat ini membawa teks, waktu, dan pembicara ke `/analyze`.

## Tambahan 19 November 2026

- `nilai_dikoreksi`: butir menegaskan nilai yang sudah dikoreksi pembicara di bukti yang sama, misalnya "sekali sehari, eh, maksud saya dua kali sehari" (nilai sebelum penanda) atau "sekali sehari, bukan dua kali" (nilai sesudah "bukan"). Alasan ini termasuk fakta tak didukung, sehingga butir tidak masuk SOAP.
- Penjangkaran ulang kutipan: bila `quote_id` pilihan model tidak mendukung butir, layanan memilih kutipan lain di jendela yang sama dengan alasan tak didukung paling sedikit. Bukti tetap verbatim. Butir yang tidak didukung kutipan mana pun tetap ditandai.
- Dedup lintas jendela: butir dengan bidang, status, konsep dan angka yang sama serta berbagi segmen bukti digabung. Butir dengan vonis terbaik dipertahankan.
- Angka lisan dinormalisasi ke digit (`app/core/numbers.py`) di transkrip final dan di awal analisis. "sekali sehari" dan "3x1" dikenali sebagai frekuensi.
