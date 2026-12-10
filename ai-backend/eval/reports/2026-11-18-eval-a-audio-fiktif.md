# Evaluasi MedVoice

Dataset fiktif pengembangan.

| Metrik | Nilai |
| --- | --- |
| `cases` | 1 |
| `wer` | 0.0427807486631016 |
| `cer` | 0.01913265306122449 |
| `item_precision` | 0.0 |
| `item_recall` | 0.0 |
| `omission_rate` | 1.0 |
| `soap_unsupported_auto` | 0.0 |
| `soap_unsupported_reviewed` | Belum terukur |
| `missed_recall` | Belum terukur |
| `codes_top_1` | 0.0 |
| `codes_top_5` | 0.0 |
| `confidence_ece` | Belum terukur |
| `confidence_count` | 0 |
| `vram_peak_mib` | 6583 |

## Butir menurut bidang

| Kelompok | precision | recall |
| --- | --- | --- |
| keluhan_utama | 0.0 | 0.0 |
| tanda_vital | 0.0 | 0.0 |
| alergi | 0.0 | 0.0 |
| obat | 0.0 | 0.0 |
| penunjang | 0.0 | 0.0 |
| diagnosis | 0.0 | Belum terukur |
| edukasi | 0.0 | Belum terukur |
| tindakan | 0.0 | Belum terukur |
| rencana | 0.0 | Belum terukur |
| keluhan_lain | 0.0 | Belum terukur |
| pemeriksaan_fisik | 0.0 | Belum terukur |

## Kode menurut sistem

| Kelompok | top_1 | top_5 | count |
| --- | --- | --- | --- |
| KFA | 0.0 | 0.0 | 1 |
| LOINC | 0.0 | 0.0 | 1 |

## Latensi per tahap (ms)

| Kelompok | p50 | p95 |
| --- | --- | --- |
| transcribe | 103201.63209999737 | 103201.63209999737 |
| analyze | 76705.9941999978 | 76705.9941999978 |

## Contoh kegagalan

- `FIKTIF-A-300S-MIXED` — {"id": "FIKTIF-A-300S-MIXED", "items": [0, 1, 2, 3, 4], "soap": [], "codes": [3, 4], "missed": []}
