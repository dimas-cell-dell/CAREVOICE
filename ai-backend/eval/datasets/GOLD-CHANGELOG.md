# Catatan perubahan kunci jawaban `gold30_draft.json`

Status: **draf, belum ditinjau klinisi** (`draft_gold_unreviewed`). Semua angka dari berkas ini wajib memakai label tersebut.

## Aturan

- Kunci jawaban disusun hanya dari `Dataset-MedVoice-30/scenarios/*.json` dan `transkrip/*.json`, sebelum model mana pun dijalankan pada 30 kasus.
- Setelah commit pertama, butir tidak boleh diubah agar cocok dengan keluaran model. Perubahan hanya untuk kesalahan yang bisa dibuktikan dari naskah. Setiap perubahan dicatat di sini dengan alasan serta hash lama dan baru.

## Konvensi penyusunan

- Status mengikuti penutur sebenarnya di naskah. Pada 15 kasus audio campuran (`channels: ["mixed"]`), pipeline tidak dapat membedakan dokter dan pasien, sehingga metrik ketat akan gagal untuk butir `dinyatakan_dokter`. Metrik ternormalisasi melaporkannya terpisah.
- Penyangkalan gejala memakai `keluhan_lain` + `dinegasi`. Riwayat yang disangkal memakai `riwayat` + `dinegasi`.
- `text` memakai digit dan satuan ringkas (`158/96 mmHg`, `36,8 °C`, `5 mg`). `evidence` tetap verbatim (bentuk kata) dari transkrip referensi.
- Satu butir = satu kalimat bukti. Koreksi yang terpisah giliran dari faktanya (mis. frekuensi amlodipin di PD-01) tidak dapat diwakili dan diuji lewat tes unit.
- `omitted_mentions` kosong: detektor "Terlewat" bergantung pada butir yang diekstrak, sehingga sebutan yang "seharusnya terlewat" tidak dapat ditetapkan sebelum model berjalan. Recall "Terlewat" diukur pada probe skenario A/B.
- `codes` kosong: fixture terminologi tidak mencakup kasus ini.

## Riwayat

| Tanggal | Perubahan | sha256 |
| --- | --- | --- |
| 2026-11-19 | Versi awal, 30 kasus, 249 butir | `b12c86ed6a4db7cbd7015f9afd71c3533b3d7ce82cfc3bc50fe93e9f5ef64826` |

# Catatan `subjektif_referensi_fiktif.json` (Revisi C)

Status: **draf, belum ditinjau klinisi**. Set uji komposer Subjektif per periode. Kasus 1 (`train`, boleh dipakai menyetel aturan) dan Kasus 2 (`validation`) disusun dari contoh baku di `PROMPT-REVISI-MEDVOICE.md` §3.2 karena tautan referensi berisi 10 kasus memerlukan login. Kasus 3 (`validation`) disusun terpisah. Butir mensimulasikan ekstraksi yang lolos validator; anotasi emas per butir berupa periode dan polaritas. Kasus validation tidak boleh dipakai menyetel aturan komposer.

| Tanggal | Perubahan | sha256 |
| --- | --- | --- |
| 2026-12-11 | Versi awal, 3 kasus, 48 butir | `040698a979569e8cbdbec0ae66a82a4d3ad5817aad4cb860b576a709792214ac` |
