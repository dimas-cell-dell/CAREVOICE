# Lembar anotasi emas

Gunakan satu lembar per rekaman fiktif. Tandai istilah yang tidak terdengar jelas sebagai bagian untuk ditinjau. Isi berdasarkan rekaman aktual, terutama ketika dialog berbeda dari naskah.

| Metadata | Isi |
| --- | --- |
| ID skenario dan versi rekaman | |
| Nama berkas audio per kanal dan durasi | |
| ID bukti persetujuan pemeran | |
| ID anotator dan tanggal | |
| ID reviewer dokter dan tanggal | |
| ID reviewer koder dan tanggal | |

## Transkrip emas

| `idx` | `start_ms` | `end_ms` | `speaker` | Teks yang terdengar | Catatan audio |
| --- | --- | --- | --- | --- | --- |
| 0 | | | | | |

Gunakan nilai `dokter`, `pasien`, atau `tidak_diketahui`. Catat peran wali dalam catatan bila relevan. Gunakan milidetik relatif terhadap awal audio. Untuk WER dan CER, sediakan pula teks UTF-8 dengan urutan segmen yang sama.

## Butir klinis emas dan kutipan

| ID butir | `field` | `status` | Deskripsi singkat | Kutipan verbatim | `segment_idxs` | Catatan dokter |
| --- | --- | --- | --- | --- | --- | --- |
| | | | | | | |

Gunakan bidang dari kontrak `app/api/schemas.py`. Catat negasi dan rencana secara eksplisit. Bila percakapan memuat dugaan, tandai dalam catatan dokter. Pertahankan ucapan yang menjadi bukti, termasuk satuan dan frekuensi bila disebutkan.

## Kode emas dan keputusan koder

| ID butir | Sistem | Versi tabel | Kode dari tabel resmi | Label resmi | Alasan jika kosong | Keputusan koder |
| --- | --- | --- | --- | --- | --- | --- |
| | | | | | | |

Gunakan versi tabel resmi yang disepakati untuk `ICD10`, `ICD9CM`, `KFA`, atau `LOINC`. Jika kode belum dapat diverifikasi, kosongkan kolom kode dan tulis alasannya.

## Pemeriksaan hasil model

| Temuan | ID butir atau kalimat SOAP | Bukti asal | Keputusan reviewer |
| --- | --- | --- | --- |
| Omisi butir | | | |
| Kalimat tanpa dukungan bukti | | | |
| Deteksi Terlewat | | | |
| Kandidat kode atau peringkat keliru | | | |
