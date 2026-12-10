# Evaluasi Dataset-MedVoice-30 — v2-prompt2-teks

> Label: **draf, belum ditinjau klinisi; suara sintesis TTS**. Mode `text`, split train, validation, 24 kasus.

- Model LLM: qwen2.5:7b-instruct-q4_K_M@845dbda0ea48
- Model STT: referensi
- Hash prompt: 7e9c0ecce89b
- Kasus jatuh ke mode manual: 0
- Observasi: `D:\MedVoice-Tools\eval30-runs\v2-prompt2-teks\observations.json`
- Perintah: `python -m eval.run_eval30 --mode text --splits train validation --name v2-prompt2-teks --score-only D:\MedVoice-Tools\eval30-runs\v2-prompt2-teks\observations.json`

## Ringkasan

| Metrik | Semua | train | validation |
| --- | --- | --- | --- |
| `cases` | 24 | 18 | 6 |
| `wer` | 0.000 | 0.000 | 0.000 |
| `cer` | 0.000 | 0.000 | 0.000 |
| `item_precision` | 0.089 | 0.089 | 0.089 |
| `item_recall` | 0.269 | 0.261 | 0.292 |
| `omission_rate` | 0.731 | 0.739 | 0.708 |
| `wer_norm` | 0.000 | 0.000 | 0.000 |
| `cer_norm` | 0.000 | 0.000 | 0.000 |
| `item_precision_norm` | 0.263 | 0.284 | 0.205 |
| `item_recall_norm` | 0.642 | 0.673 | 0.542 |
| `omission_rate_norm` | 0.358 | 0.327 | 0.458 |
| `status_relaxed_norm` | 20 | 16 | 4 |
| `items_predicted` | 608 | 451 | 157 |
| `soap_unsupported_auto` | 0.000 | 0.000 | 0.000 |
| `soap_unsupported_reviewed` | - | - | - |
| `missed_recall` | - | - | - |
| `codes_top_1` | - | - | - |
| `codes_top_5` | - | - | - |
| `confidence_ece` | - | - | - |
| `confidence_count` | 0 | 0 | 0 |
| `vram_peak_mib` | - | - | - |

## Per spesialisasi

| Metrik | anak | penyakit_dalam | saraf |
| --- | --- | --- | --- |
| `wer` | 0.000 | 0.000 | 0.000 |
| `cer` | 0.000 | 0.000 | 0.000 |
| `item_precision` | 0.088 | 0.093 | 0.086 |
| `item_recall` | 0.265 | 0.271 | 0.270 |
| `omission_rate` | 0.735 | 0.729 | 0.730 |
| `wer_norm` | 0.000 | 0.000 | 0.000 |
| `cer_norm` | 0.000 | 0.000 | 0.000 |
| `item_precision_norm` | 0.288 | 0.266 | 0.238 |
| `item_recall_norm` | 0.647 | 0.657 | 0.619 |
| `omission_rate_norm` | 0.353 | 0.343 | 0.381 |
| `soap_unsupported_auto` | 0.000 | 0.000 | 0.000 |
| `soap_unsupported_reviewed` | - | - | - |

## Per kanal

| Metrik | campuran | dua_kanal |
| --- | --- | --- |
| `wer` | 0.000 | 0.000 |
| `cer` | 0.000 | 0.000 |
| `item_precision` | 0.083 | 0.094 |
| `item_recall` | 0.235 | 0.303 |
| `omission_rate` | 0.765 | 0.697 |
| `wer_norm` | 0.000 | 0.000 |
| `cer_norm` | 0.000 | 0.000 |
| `item_precision_norm` | 0.279 | 0.251 |
| `item_recall_norm` | 0.598 | 0.687 |
| `omission_rate_norm` | 0.402 | 0.313 |
| `soap_unsupported_auto` | 0.000 | 0.000 |
| `soap_unsupported_reviewed` | - | - |

## Butir per bidang

| Bidang | Presisi ketat | Recall ketat | Presisi norm | Recall norm |
| --- | --- | --- | --- | --- |
| alergi | 0.000 | 0.000 | 0.250 | 0.667 |
| diagnosis | 0.000 | - | 0.000 | - |
| edukasi | 0.000 | - | 0.000 | - |
| keluhan_lain | 0.100 | 0.420 | 0.168 | 0.620 |
| keluhan_utama | 0.180 | 0.234 | 0.420 | 0.447 |
| obat | 0.000 | 0.000 | 0.667 | 0.571 |
| pemeriksaan_fisik | 0.036 | 0.091 | 0.333 | 0.818 |
| penunjang | 0.016 | 0.077 | 0.179 | 0.769 |
| rencana | 0.250 | 0.143 | 0.500 | 0.214 |
| riwayat | 0.179 | 0.586 | 0.270 | 0.828 |
| tanda_vital | 0.000 | 0.000 | 0.923 | 0.923 |
| tindakan | 0.062 | 1.000 | 0.067 | 1.000 |

## Latensi (ms)

| Tahap | p50 | p95 |
| --- | --- | --- |
| analyze | 48029 | 63250 |
