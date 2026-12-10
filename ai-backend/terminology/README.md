# Terminologi MedVoice

Indeks SQLite menerima satu versi per sistem. Implementasi memakai FTS5/BM25, kemiripan teks, dan embedding. Kandidat diperingkat kembali dengan Ollama pada jalur resmi. Model hanya dapat memilih satu kandidat atau mengosongkan pilihan. Layanan memeriksa ulang kode terhadap kandidat dan tabel. Saran berstatus `saran` untuk tinjauan dokter, dengan `confidence=null` sampai kalibrasi tersedia.

## Fixture pengembangan

```powershell
uv run --locked python -m terminology.importers.build --fixture --output .local/terminology-fiktif.sqlite
uv run --locked python -m eval.run_terminology_smoke --database .local/terminology-fiktif.sqlite --report eval/reports/terminologi-fiktif.json
```

Arahkan `TERMINOLOGY_DATABASE` ke berkas keluaran dan jalankan `AI_PROVIDER=local`. Endpoint pencarian, lookup, serta status tabel tersedia dengan indeks ini. `ANALYSIS_PROVIDER=ollama` mengaktifkan pemetaan pada alur analisis. Fixture memakai embedding trigram dan pemilih peringkat pertama yang deterministik. Prefix `FAKE-`, versi `fixture-*`, dan label `CONTOH FIKTIF` membedakan hasil pengembangan.

## Berkas resmi yang diperlukan

| Sistem | Berkas dan metadata |
| --- | --- |
| ICD-10 | Tabel diagnosis yang ditetapkan untuk penggunaan rumah sakit dalam INA-CBG atau iDRG, termasuk versi, penyesuaian Indonesia jika berlaku, dan izin penggunaan. [Pedoman Kemenkes](https://jdih.kemkes.go.id/documents/peraturan-menteri-kesehatan-nomor-26-tahun-2021), [Kebijakan WHO](https://www.who.int/about/policies/publishing/copyright) |
| ICD-9-CM | Tabel tindakan yang dipakai rumah sakit, dengan versi serta penyesuaian Indonesia bila berlaku. [Kurikulum pengodean Kemenkes](https://ditmutunakes.kemkes.go.id/index.php/detail-kurikulum-pelatihan/kurikulum-pelatihan-pengkodean-diagnosis-penyakit-dan-tindakan-bagi-tenaga-koder-di-fasilitas-pelayanan-kesehatan-tingkat-lanjut-fpktl-dalam-program-jaminan-kesehatan-nasional/4d7a637a4e544d794d7a59744d7a417a4d6930304d6a4d344c5749774d7a557a4d7a4d31) |
| KFA | Ekspor produk obat resmi dengan kode, nama tampilan, versi atau tanggal snapshot, dan sinonim yang disetujui. [Dokumentasi KFA SATUSEHAT](https://satusehat.kemkes.go.id/platform/docs/id/master-data/kfa/rest-api-kfa/) |
| LOINC | Rilis yang dipilih, `Loinc.csv` atau hasil ekspor resmi, versi, dan konfirmasi penerimaan lisensi. [Lisensi Regenstrief](https://loinc.org/kb/license) |

Simpan berkas resmi dan indeks hasil impor dalam penyimpanan terbatas di luar Git. Bentuk input antara adalah CSV UTF-8 dengan header `system,version,code,display,aliases`. Teruskan nama dan kode dari sumber, pertahankan tanda baca kode, serta masukkan hanya sinonim yang ditinjau. Berkas mentah baru dapat dipetakan setelah format dan versinya diterima.

Impor dari berkas resmi yang sudah dinormalisasi menggunakan `uv run --locked python -m terminology.importers.build --input <berkas.csv> --output <indeks-baru.sqlite>`. Opsi `--input` bisa diulang. Atur `TERMINOLOGY_EMBEDDING_MODEL` ke model Ollama lokal yang sudah dimuat dari sumber melalui persetujuan pengembangan. Bawaan mengarah ke `bge-m3:latest`. Saat query, versi model harus sama dengan indeks. Embedding pada tabel resmi, kinerja basis data berukuran penuh, kalibrasi, dan akurasi dengan kode emas klinis belum diverifikasi.
