# Paket persiapan pilot

Dokumen ini untuk peninjauan tim rumah sakit. Lingkungan lokal saat ini memakai data fiktif. Pelaksanaan sandbox resmi dan pilot memerlukan identitas fasilitas, pemilik integrasi, serta keputusan tata kelola.

## Keputusan integrasi

| Bagian | Yang harus ditetapkan | Bukti penerimaan |
| --- | --- | --- |
| Tanda tangan elektronik | Pilih PSrE dan dokumentasi sandbox, mekanisme otorisasi dokter, dan format dokumen yang ditandatangani. Bind tanda tangan ke versi SOAP dan identitas dokter. | Uji penandatanganan, validasi dokumen, kedaluwarsa, pengulangan, dan dokumen yang diedit setelah persetujuan. [Regulasi PSrE Komdigi](https://jdih.komdigi.go.id/index.php/produk_hukum/view/id/833/t/peraturan%2Bmenteri%2Bkomunikasi%2Bdan%2Binformatika%2Bnomor%2B11%2Btahun%2B2022) |
| SATUSEHAT | Sediakan organisasi dan lokasi sandbox, data fiktif dan referensi IHS yang diterbitkan lingkungan test, serta kontrak sumber pemetaan identitas. | Dokter dan tenant yang sesuai dapat memetakan kunjungan. Keberterimaan Encounter, Condition, Procedure, Observation dan MedicationRequest dicatat per resource. [Playbook rawat jalan](https://satusehat.kemkes.go.id/platform/docs/id/interoperability/rme-rawat-jalan/) |
| SIMRS | Mohon spesifikasi antrean dan penulisan SOAP, metode autentikasi, contoh respons serta data fixture Godifa. Khanza dan SIMGOS mengikuti pemetaan yang diverifikasi terhadap format tiap situs. | Sinkron antrean, pembatasan akses tenant/dokter, idempotensi, kegagalan terstruktur dan rekonsiliasi pengiriman. |

Adapter SATUSEHAT yang ada menyusun `Composition` dan `Condition` dari SOAP yang sudah disetujui. Pemetaan referensi lokal dibatasi tenant dan dokter. Registrasi bersifat opsional lewat lima pengaturan `SATUSEHAT_*` di `.env.example` milik Go. Snapshot JSON pemetaan dimuat saat startup dan memuat `client_id`, `no_rawat`, `doctor_simrs_id`, serta `refs` dengan `patient`, `encounter`, `practitioner`, dan `organization`. Penyedia sumber, resource lain, serta keberterimaan transaksi tetap memerlukan lingkungan sandbox resmi. [Tipe ID FHIR R4](https://www.hl7.org/fhir/R4/datatypes.html#id)

## Draf DPIA

Tujuan pemrosesan adalah menyusun draf dokumentasi rawat jalan dan saran kode untuk tinjauan dokter atau koder. Fasilitas mengisi identitas pengendali dan prosesor, dasar pemrosesan, kategori subjek dan data, volume, penerima, lokasi salinan, serta kanal permintaan hak subjek. Catat siapa yang memeriksa akses, kebutuhan setiap kategori data, dan hasil konsultasi penanggung jawab sebelum menandatangani DPIA.

| Risiko yang dinilai | Kontrol dan bukti yang diperiksa | Penanggung jawab yang ditetapkan fasilitas |
| --- | --- | --- |
| Transkrip atau kutipan keliru memengaruhi catatan klinis | Tautan sumber, koreksi dokter, persetujuan sebelum pengiriman, dan hasil evaluasi atas sampel yang ditinjau klinisi. | Penanggung jawab klinis |
| Audio atau catatan terbaca oleh pihak yang keliru | Uji hak dokter dan tenant, enkripsi transfer, serta audit baca dan kirim dengan identitas aktor. | Keamanan informasi dan pengelola aplikasi |
| Salinan atau berkas sementara bertahan melebihi masa simpan | Uji penghapusan pada jalur normal, proses terhenti, cadangan, dan hasil restore. | Pengelola penyimpanan dan rekam medis |
| Pengiriman gagal, ganda, atau salah kunjungan | Uji referensi kunjungan, idempotensi, rekonsiliasi, dan pelacakan respons sistem tujuan. | Pengelola integrasi |

Untuk tiap risiko, catat kemungkinan, dampak, kontrol yang benar-benar diuji, risiko residual, keputusan penerimaan, tanggal, dan pemilik tindak lanjut. Tinjau kembali bila tujuan, model, data, penerima, atau desain penyimpanan berubah.

## Draf kebijakan retensi

Fasilitas menetapkan tujuan, pemilik, masa simpan, dasar penahanan, cara menghapus, bukti penghapusan, dan pengecualian untuk setiap jenis data. Tetapkan jadwal di bawah ini sebelum memakai data pasien. [Alur data saat ini](DATA-GOVERNANCE.md)

| Data | Perilaku lokal | Yang ditetapkan fasilitas |
| --- | --- | --- |
| Audio unggahan dan berkas sementara AI | Go menghapus audio setelah transkripsi selesai atau gagal ketika `KEEP_AUDIO=false`. FFmpeg membersihkan direktori pada penyelesaian dan galat yang ditangani. | Lama maksimum audio tertahan, pembersihan setelah proses terhenti, dan siapa yang memeriksa audit penghapusan. |
| Segmen transkrip | Worker memakai `TRANSCRIPT_RETENTION_DAYS`, dengan bawaan 30 hari di pengembangan. | Jadwal transkrip pilot dan verifikasi penghapusan segmen yang lewat masa simpan. |
| Kutipan, butir, SOAP disetujui, dan catatan SIMRS | Disimpan sebagai artefak terpisah dari segmen. | Klasifikasi per artefak dan jadwal sesuai kebijakan rekam medis, termasuk mekanisme penahanan dan pemenuhan permintaan yang sah. |
| Audit, webhook, ekspor, cadangan, dan salinan restore | Dikelola pada alur dan media terpisah. | Jadwal dan akses tiap media, penghapusan pada salinan tujuan, dan pemeriksaan data kedaluwarsa setelah restore. |

## Prosedur insiden untuk ditinjau fasilitas

1. Catat waktu deteksi, sistem terdampak, pelapor, dan petugas jaga. Eskalasikan ke pengendali data melalui kanal insiden yang ditetapkan fasilitas.
2. Batasi akses atau hentikan alur terdampak. Amankan bukti dengan akses terbatas dan catat tiap tindakan beserta waktunya.
3. Tentukan cakupan, jenis data, subjek terdampak, waktu kejadian, serta penanganan. Dokumentasikan dasar keputusan dan tenggat bersama penanggung jawab pelindungan data.
4. Bila terjadi kegagalan pelindungan data pribadi, siapkan pemberitahuan tertulis kepada subjek dan lembaga dalam tenggat 3 × 24 jam sesuai Pasal 46. Cantumkan data yang terungkap, kapan dan bagaimana kejadian berlangsung, serta penanganan dan pemulihan. Simpan bukti pengiriman. [UU Pelindungan Data Pribadi](https://www.peraturan.go.id/files/Salinan%2BUU%2BNomor%2B27%2BTahun%2B2022.pdf)
5. Pulihkan layanan setelah akses dan integritas diperiksa. Catat akar masalah, perbaikan, pemilik tindak lanjut, dan hasil latihan prosedur.

## Daftar periksa bukti ISO 27001

- [ ] Inventaris aset, alur data, pemilik aset, dan daftar risiko disetujui.
- [ ] Pemberian, perubahan, pencabutan, dan peninjauan akses memiliki bukti.
- [ ] Perubahan kode, model, konfigurasi, dan integrasi dapat ditelusuri ke pengujian dan persetujuan.
- [ ] Pemasok, pertukaran data, serta tanggung jawab tiap pihak tercatat.
- [ ] Pemantauan, audit, respons insiden, dan latihan notifikasi memiliki bukti.
- [ ] Cadangan terenkripsi dapat dipulihkan pada lingkungan terisolasi dan hasilnya dicatat.

Gunakan pemetaan kontrol resmi yang dipilih fasilitas. [Penempatan on-prem dan bukti operasional](DEPLOY.md)

## Persiapan setelah pilot

Definisikan format resume medis pulang dan daftar kelengkapan klaim bersama koder. Pertahankan referensi tiap elemen ke sesi atau CPPT asal dan riwayat perubahan. Jadwalkan penilaian ketepatan coding dan persetujuan sebelum menghubungkan grouper resmi. Diarisasi satu mikrofon, unggah ulang terenkripsi, modul perawat dan rawat inap, serta ringkasan pasien membutuhkan pengujian akses dan pemulihan pada lingkungan pilot.
