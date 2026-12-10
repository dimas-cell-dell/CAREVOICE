# Evaluasi Dataset-MedVoice-30 — v3-validator-p2-val-teks

> Label: **draf, belum ditinjau klinisi; suara sintesis TTS**. Mode `text`, split validation, 6 kasus.

- Model LLM: qwen2.5:7b-instruct-q4_K_M@845dbda0ea48
- Model STT: referensi
- Hash prompt: 250a55c417e4
- Kasus jatuh ke mode manual: 0
- Observasi: `D:\MedVoice-Tools\eval30-runs\v3-validator-p2-val-teks\observations.json`
- Perintah: `python -m eval.run_eval30 --mode text --splits validation --name v3-validator-p2-val-teks`

## Ringkasan

| Metrik | Semua | validation |
| --- | --- | --- |
| `cases` | 6 | 6 |
| `wer` | 0.000 | 0.000 |
| `cer` | 0.000 | 0.000 |
| `item_precision` | 0.143 | 0.143 |
| `item_recall` | 0.458 | 0.458 |
| `omission_rate` | 0.542 | 0.542 |
| `wer_norm` | 0.000 | 0.000 |
| `cer_norm` | 0.000 | 0.000 |
| `item_precision_norm` | 0.260 | 0.260 |
| `item_recall_norm` | 0.812 | 0.812 |
| `omission_rate_norm` | 0.188 | 0.188 |
| `status_relaxed_norm` | 5 | 5 |
| `items_predicted` | 154 | 154 |
| `soap_unsupported_auto` | 0.000 | 0.000 |
| `soap_unsupported_reviewed` | - | - |
| `missed_recall` | - | - |
| `codes_top_1` | - | - |
| `codes_top_5` | - | - |
| `confidence_ece` | - | - |
| `confidence_count` | 0 | 0 |
| `vram_peak_mib` | - | - |

## Per spesialisasi

| Metrik | anak | penyakit_dalam | saraf |
| --- | --- | --- | --- |
| `wer` | 0.000 | 0.000 | 0.000 |
| `cer` | 0.000 | 0.000 | 0.000 |
| `item_precision` | 0.133 | 0.164 | 0.128 |
| `item_recall` | 0.500 | 0.562 | 0.312 |
| `omission_rate` | 0.500 | 0.438 | 0.688 |
| `wer_norm` | 0.000 | 0.000 | 0.000 |
| `cer_norm` | 0.000 | 0.000 | 0.000 |
| `item_precision_norm` | 0.246 | 0.241 | 0.308 |
| `item_recall_norm` | 0.875 | 0.812 | 0.750 |
| `omission_rate_norm` | 0.125 | 0.188 | 0.250 |
| `soap_unsupported_auto` | 0.000 | 0.000 | 0.000 |
| `soap_unsupported_reviewed` | - | - | - |

## Per kanal

| Metrik | campuran | dua_kanal |
| --- | --- | --- |
| `wer` | 0.000 | 0.000 |
| `cer` | 0.000 | 0.000 |
| `item_precision` | 0.169 | 0.113 |
| `item_recall` | 0.560 | 0.348 |
| `omission_rate` | 0.440 | 0.652 |
| `wer_norm` | 0.000 | 0.000 |
| `cer_norm` | 0.000 | 0.000 |
| `item_precision_norm` | 0.275 | 0.243 |
| `item_recall_norm` | 0.880 | 0.739 |
| `omission_rate_norm` | 0.120 | 0.261 |
| `soap_unsupported_auto` | 0.000 | 0.000 |
| `soap_unsupported_reviewed` | - | - |

## Butir per bidang

| Bidang | Presisi ketat | Recall ketat | Presisi norm | Recall norm |
| --- | --- | --- | --- | --- |
| diagnosis | 0.000 | - | 0.000 | - |
| keluhan_lain | 0.155 | 0.786 | 0.174 | 0.857 |
| keluhan_utama | 0.227 | 0.385 | 0.409 | 0.692 |
| obat | 0.000 | - | - | - |
| pemeriksaan_fisik | 0.077 | 0.200 | 0.308 | 0.800 |
| penunjang | 0.000 | 0.000 | 0.111 | 0.500 |
| rencana | 0.000 | 0.000 | 0.400 | 0.667 |
| riwayat | 0.278 | 0.714 | 0.389 | 1.000 |
| tanda_vital | 0.000 | 0.000 | 1.000 | 1.000 |
| tindakan | 0.000 | - | 0.000 | - |

## Latensi (ms)

| Tahap | p50 | p95 |
| --- | --- | --- |
| analyze | 49425 | 60467 |
