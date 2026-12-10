# Evaluasi Dataset-MedVoice-30 — v2-validator-p1-teks

> Label: **draf, belum ditinjau klinisi; suara sintesis TTS**. Mode `text`, split train, validation, 24 kasus.

- Model LLM: qwen2.5:7b-instruct-q4_K_M@845dbda0ea48
- Model STT: referensi
- Hash prompt: 250a55c417e4
- Kasus jatuh ke mode manual: 0
- Observasi: `D:\MedVoice-Tools\eval30-runs\v2-validator-p1-teks\observations.json`
- Perintah: `python -m eval.run_eval30 --mode text --splits train validation --name v2-validator-p1-teks --score-only D:\MedVoice-Tools\eval30-runs\v2-validator-p1-teks\observations.json`

## Ringkasan

| Metrik | Semua | train | validation |
| --- | --- | --- | --- |
| `cases` | 24 | 18 | 6 |
| `wer` | 0.000 | 0.000 | 0.000 |
| `cer` | 0.000 | 0.000 | 0.000 |
| `item_precision` | 0.090 | 0.074 | 0.130 |
| `item_recall` | 0.259 | 0.203 | 0.438 |
| `omission_rate` | 0.741 | 0.797 | 0.562 |
| `wer_norm` | 0.000 | 0.000 | 0.000 |
| `cer_norm` | 0.000 | 0.000 | 0.000 |
| `item_precision_norm` | 0.254 | 0.259 | 0.242 |
| `item_recall_norm` | 0.687 | 0.654 | 0.792 |
| `omission_rate_norm` | 0.313 | 0.346 | 0.208 |
| `status_relaxed_norm` | 18 | 13 | 5 |
| `items_predicted` | 580 | 419 | 161 |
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
| `item_precision` | 0.103 | 0.090 | 0.074 |
| `item_recall` | 0.309 | 0.243 | 0.222 |
| `omission_rate` | 0.691 | 0.757 | 0.778 |
| `wer_norm` | 0.000 | 0.000 | 0.000 |
| `cer_norm` | 0.000 | 0.000 | 0.000 |
| `item_precision_norm` | 0.272 | 0.250 | 0.239 |
| `item_recall_norm` | 0.779 | 0.614 | 0.667 |
| `omission_rate_norm` | 0.221 | 0.386 | 0.333 |
| `soap_unsupported_auto` | 0.000 | 0.000 | 0.000 |
| `soap_unsupported_reviewed` | - | - | - |

## Per kanal

| Metrik | campuran | dua_kanal |
| --- | --- | --- |
| `wer` | 0.000 | 0.000 |
| `cer` | 0.000 | 0.000 |
| `item_precision` | 0.094 | 0.086 |
| `item_recall` | 0.255 | 0.263 |
| `omission_rate` | 0.745 | 0.737 |
| `wer_norm` | 0.000 | 0.000 |
| `cer_norm` | 0.000 | 0.000 |
| `item_precision_norm` | 0.270 | 0.241 |
| `item_recall_norm` | 0.667 | 0.707 |
| `omission_rate_norm` | 0.333 | 0.293 |
| `soap_unsupported_auto` | 0.000 | 0.000 |
| `soap_unsupported_reviewed` | - | - |

## Butir per bidang

| Bidang | Presisi ketat | Recall ketat | Presisi norm | Recall norm |
| --- | --- | --- | --- | --- |
| alergi | 0.000 | 0.000 | 0.231 | 1.000 |
| diagnosis | 0.000 | - | 0.000 | - |
| edukasi | 0.000 | - | 0.000 | - |
| keluhan_lain | 0.112 | 0.400 | 0.173 | 0.600 |
| keluhan_utama | 0.091 | 0.234 | 0.271 | 0.681 |
| obat | 0.034 | 0.143 | 0.600 | 0.429 |
| pemeriksaan_fisik | 0.026 | 0.091 | 0.237 | 0.818 |
| penunjang | 0.030 | 0.077 | 0.226 | 0.538 |
| rencana | 0.056 | 0.071 | 0.389 | 0.500 |
| riwayat | 0.187 | 0.586 | 0.267 | 0.828 |
| tanda_vital | 0.000 | 0.000 | 1.000 | 0.885 |
| tindakan | 0.000 | 0.000 | 0.000 | 0.000 |

## Latensi (ms)

| Tahap | p50 | p95 |
| --- | --- | --- |
| analyze | 43067 | 57011 |
