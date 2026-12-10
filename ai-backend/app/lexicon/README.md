# Kamus lokal MedVoice (v1)

Berkas JSON di folder ini adalah **data yang ditinjau**, bukan kode. Setiap perubahan wajib diukur dengan `scripts/eval30.ps1` (split `validation`) dan `eval.run_stability`, lalu dicatat di `docs/PROGRESS.md`.

| Berkas | Isi | Dipakai oleh |
| --- | --- | --- |
| `obat_generik.json` | Nama generik → ejaan lain (Inggris/varian) | `validate.DRUGS`, `SYNONYMS`, detektor Terlewat (`obat`) |
| `obat_merek_generik.json` | Merek dagang → generik. **Draf, perlu tinjauan apoteker** | `validate.DRUGS`, `SYNONYMS` |
| `awam_medis.json` | Istilah awam → istilah medis | Rujukan prompt dan normalisasi evaluasi (P3) |
| `singkatan.json` | Singkatan klinis → kepanjangan | Rujukan prompt dan normalisasi evaluasi (P3) |
| `istilah_klinis.json` | Pemeriksaan/penunjang yang dicari detektor Terlewat | `validate.VOCAB` |
| `istilah_campuran.json` | Istilah Inggris/Latin yang lazim disisipkan | Rujukan prompt (P3) |
| `whisper_hotwords.json` | Urutan istilah `initial_prompt`/`hotwords` Whisper | `stt.MEDICAL_TERMS` (maks. 600 karakter) |

Aturan:

- Kunci dibandingkan tanpa membedakan huruf besar/kecil dan harus unik per berkas (`tests/test_lexicon.py`).
- Kunci berawalan `_` adalah metadata (sumber, keterangan) dan diabaikan pemuat.
- Setiap merek di `obat_merek_generik.json` harus menunjuk generik yang ada di `obat_generik.json`.
- Perluasan `whisper_hotwords.json` mengubah perilaku STT dan diukur terpisah (WER token klinis).
- Kamus ini hanya untuk data fiktif. Sebelum pilot, daftar obat harus dicocokkan dengan KFA resmi.
