# Evaluasi Dataset-MedVoice-30 — baseline-v1-teks

> Label: **draf, belum ditinjau klinisi; suara sintesis TTS**. Mode `text`, split train, validation, 24 kasus.

- Model LLM: qwen2.5:7b-instruct-q4_K_M@845dbda0ea48
- Model STT: referensi
- Hash prompt: 250a55c417e4
- Kasus jatuh ke mode manual: 0
- Observasi: `D:\MedVoice-Tools\eval30-runs\baseline-v1-teks\observations.json`
- Perintah: `python -m eval.run_eval30 --mode text --splits train validation --name baseline-v1-teks --score-only D:\MedVoice-Tools\eval30-runs\baseline-v1-teks\observations.json`

## Ringkasan

| Metrik | Semua | train | validation |
| --- | --- | --- | --- |
| `cases` | 24 | 18 | 6 |
| `wer` | 0.000 | 0.000 | 0.000 |
| `cer` | 0.000 | 0.000 | 0.000 |
| `item_precision` | 0.056 | 0.048 | 0.076 |
| `item_recall` | 0.174 | 0.144 | 0.271 |
| `omission_rate` | 0.826 | 0.856 | 0.729 |
| `wer_norm` | 0.000 | 0.000 | 0.000 |
| `cer_norm` | 0.000 | 0.000 | 0.000 |
| `item_precision_norm` | 0.174 | 0.185 | 0.145 |
| `item_recall_norm` | 0.463 | 0.464 | 0.458 |
| `omission_rate_norm` | 0.537 | 0.536 | 0.542 |
| `status_relaxed_norm` | 17 | 14 | 3 |
| `items_predicted` | 628 | 457 | 171 |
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
| `item_precision` | 0.053 | 0.062 | 0.053 |
| `item_recall` | 0.162 | 0.186 | 0.175 |
| `omission_rate` | 0.838 | 0.814 | 0.825 |
| `wer_norm` | 0.000 | 0.000 | 0.000 |
| `cer_norm` | 0.000 | 0.000 | 0.000 |
| `item_precision_norm` | 0.194 | 0.176 | 0.149 |
| `item_recall_norm` | 0.529 | 0.443 | 0.413 |
| `omission_rate_norm` | 0.471 | 0.557 | 0.587 |
| `soap_unsupported_auto` | 0.000 | 0.000 | 0.000 |
| `soap_unsupported_reviewed` | - | - | - |

## Per kanal

| Metrik | campuran | dua_kanal |
| --- | --- | --- |
| `wer` | 0.000 | 0.000 |
| `cer` | 0.000 | 0.000 |
| `item_precision` | 0.060 | 0.052 |
| `item_recall` | 0.186 | 0.162 |
| `omission_rate` | 0.814 | 0.838 |
| `wer_norm` | 0.000 | 0.000 |
| `cer_norm` | 0.000 | 0.000 |
| `item_precision_norm` | 0.199 | 0.150 |
| `item_recall_norm` | 0.500 | 0.424 |
| `omission_rate_norm` | 0.500 | 0.576 |
| `soap_unsupported_auto` | 0.000 | 0.000 |
| `soap_unsupported_reviewed` | - | - |

## Butir per bidang

| Bidang | Presisi ketat | Recall ketat | Presisi norm | Recall norm |
| --- | --- | --- | --- | --- |
| alergi | 0.000 | 0.000 | 0.154 | 0.667 |
| diagnosis | 0.000 | - | 0.000 | - |
| edukasi | 0.000 | - | 0.000 | - |
| keluhan_lain | 0.101 | 0.320 | 0.179 | 0.520 |
| keluhan_utama | 0.103 | 0.255 | 0.282 | 0.617 |
| obat | 0.000 | 0.000 | 1.000 | 0.429 |
| pemeriksaan_fisik | 0.000 | 0.000 | 0.208 | 0.455 |
| penunjang | 0.000 | 0.000 | 0.000 | 0.000 |
| rencana | 0.000 | 0.000 | 0.000 | 0.000 |
| riwayat | 0.076 | 0.241 | 0.121 | 0.379 |
| tanda_vital | 0.000 | 0.000 | 0.218 | 0.654 |
| tindakan | 0.000 | 0.000 | 0.000 | 0.000 |

## Latensi (ms)

| Tahap | p50 | p95 |
| --- | --- | --- |
| analyze | 56148 | 73678 |
