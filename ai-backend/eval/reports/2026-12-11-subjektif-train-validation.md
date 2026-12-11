# Evaluasi komposer Subjektif per periode

Tanggal 2026-12-11. Dataset `subjektif_referensi_fiktif.json` (status `draft_gold_unreviewed`). Mode deterministik; butir masukan = ekstraksi emas, jadi galat STT/LLM tidak ikut diukur.

| Split | Kasus | Butir | Periode | Urutan (pasangan) | Polaritas | Halusinasi | Negatif lengkap | Format |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| train | 1 | 20 | 0.95 | 1.0 | 0.95 | 0 | 0.909 | 1.0 |
| validation | 2 | 28 | 0.929 | 1.0 | 0.893 | 0 | 0.857 | 1.0 |

## FIKTIF-S-01 (train)

```
[5 Tahun Sebelum Masuk Rumah Sakit] Riwayat darah tinggi (+).
[5 Tahun Sebelum Masuk Rumah Sakit] Pasien mengonsumsi amlodipin 5 mg diminum malam.
[5 Tahun Sebelum Masuk Rumah Sakit] Pasien minum obat tidak rutin, cuma kalau tengkuk kaku atau kepala pusing.
[5 Tahun Sebelum Masuk Rumah Sakit] Kencing manis (-), kolesterol (-), sakit jantung (-), merokok (-).
[3 Hari Sebelum Masuk Rumah Sakit] Dada tengah pegal kalau jalan cepat atau naik tangga, 5 sampai 10 menit, hilang kalau istirahat (+).
[3 Hari Sebelum Masuk Rumah Sakit] Sesak (-), berdebar (-), demam (-), batuk (-).
[Hari Masuk Rumah Sakit] Pasien datang dengan keluhan nyeri dada kiri seperti tertindih beban berat (+).
[Hari Masuk Rumah Sakit] Nyeri menjalar ke bahu kiri dan rahang bawah (+), nyeri menetap (+), keringat dingin (+), mual (+).
[Hari Masuk Rumah Sakit] Membaik dengan istirahat (-), muntah (-).
```

| Butir | Periode emas | Periode | Polaritas emas | Polaritas |
| --- | --- | --- | --- | --- |
| tidak minum obat | 3 Hari Sebelum Masuk Rumah Sakit | (hilang) | - | ? |

## FIKTIF-S-02 (validation)

```
[4 Hari Sebelum Masuk Rumah Sakit] Pasien minum parasetamol, demam turun sebentar terus naik lagi.
[4 Hari Sebelum Masuk Rumah Sakit] Demam tinggi mendadak (+), kepala nyeri (+), belakang mata nyeri (+), sendi dan otot pegal (+).
[4 Hari Sebelum Masuk Rumah Sakit] Batuk (-), pilek (-).
[Hari Masuk Rumah Sakit] Pasien datang dengan keluhan badan lemas sekali (+).
[Hari Masuk Rumah Sakit] Gusi berdarah waktu sikat gigi (+), demam mulai turun (+), mual (+), muntah 2 kali sejak pagi (+), ulu hati nyeri (+), bintik merah di lengan bawah (+), makan minum berkurang (+), BAB biasa (+), kencing lancar warnanya kuning pekat (+).
[Hari Masuk Rumah Sakit] Mimisan (-), BAB hitam (-).
```

| Butir | Periode emas | Periode | Polaritas emas | Polaritas |
| --- | --- | --- | --- | --- |
| BAB biasa | Hari Masuk Rumah Sakit | Hari Masuk Rumah Sakit | (tanpa) | + |
| kencing lancar warnanya kuning pekat | Hari Masuk Rumah Sakit | Hari Masuk Rumah Sakit | (tanpa) | + |

## FIKTIF-S-03 (validation)

```
[10 Tahun Sebelum Masuk Rumah Sakit] Riwayat asma (+).
[10 Tahun Sebelum Masuk Rumah Sakit] Pasien pakai inhaler salbutamol kalau kambuh.
[10 Tahun Sebelum Masuk Rumah Sakit] Cepat capek (+).
[10 Tahun Sebelum Masuk Rumah Sakit] Dada tidak nyeri.
[10 Tahun Sebelum Masuk Rumah Sakit] Merokok (-).
[1 Minggu Sebelum Masuk Rumah Sakit] Batuk pilek (+), batuk berdahak warna putih (+).
[1 Minggu Sebelum Masuk Rumah Sakit] Demam (-).
[Hari Masuk Rumah Sakit] Pasien datang dengan keluhan sesak napas, napasnya bunyi ngik-ngik (+).
```

| Butir | Periode emas | Periode | Polaritas emas | Polaritas |
| --- | --- | --- | --- | --- |
| cepat capek | Hari Masuk Rumah Sakit | 10 Tahun Sebelum Masuk Rumah Sakit | + | + |
| dada tidak nyeri | Hari Masuk Rumah Sakit | 10 Tahun Sebelum Masuk Rumah Sakit | - | (tanpa) |
