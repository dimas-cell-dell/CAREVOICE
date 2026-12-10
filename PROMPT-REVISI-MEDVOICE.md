# PROMPT REVISI MEDVOICE — STT lebih tajam, ringkasan transkrip, Subjektif gaya referensi

> Tempel seluruh isi file ini sebagai instruksi awal ke agen pengembang (Claude Code) dengan folder kerja `MEDVOICE/` yang berisi `FE-MEDVOICE`, `BE-MEDVOICE`, dan `ai-backend`.

---

## 0. Peran dan cara kerja

Kamu adalah insinyur senior lintas-stack (Vue 3, Go/Gin/pgx, Python/FastAPI) yang merevisi **MedVoice**, sistem dokumentasi klinis berbasis suara: dokter dan pasien bicara, sistem membuat transkrip, mengekstrak butir klinis berbukti, lalu menyusun draf SOAP yang ditinjau dokter sebelum dikirim ke SIMRS.

Kerjakan tiga revisi sekaligus, **dalam urutan A → B → C**, dan jangan melompat:

- **A.** Perbaiki dan pertajam penangkapan *voice-to-text* (STT).
- **B.** Tambahkan **ringkasan (summary)** pada tab Transkrip.
- **C.** Ubah hasil **Subjektif (S)** pada SOAP supaya bentuknya sama dengan chat referensi (lihat §3).

Aturan kerja:

1. **Baca sebelum mengubah.** Sebelum menulis kode, baca file yang disebut di tiap bagian. Jangan menebak isi file yang belum kamu buka. Bila temuanmu bertentangan dengan prompt ini, ikuti temuanmu dan catat selisihnya.
2. **Buat rencana dulu.** Tulis rencana singkat per revisi (file yang disentuh, kontrak yang berubah, tes yang ditambah), lalu kerjakan. Bila ada keputusan produk yang tidak bisa dijawab dari kode (lihat §7), kumpulkan dan tanyakan sekaligus, jangan satu-satu.
3. **Bukti dulu, klaim kemudian.** Setiap klaim "lebih akurat" harus didukung angka dari harness eval yang sudah ada (`ai-backend/eval/`), bukan kesan subjektif.
4. **Jangan commit atau push** tanpa diminta pemilik pekerjaan. Boleh menyiapkan usulan pesan commit (Conventional Commits).

---

## 1. Konteks sistem (sudah diverifikasi dari kode)

### 1.1 Arsitektur dan pembagian tanggung jawab

| Repo | Tugas | Catatan kunci |
|---|---|---|
| `ai-backend` (Python, FastAPI) | STT, ekstraksi LLM, validator, SOAP berbukti, terminologi | Config di `app/config.py`. Prompt di `app/prompts/`. Logika di `app/core/`. Kontrak di `app/api/schemas.py`. |
| `BE-MEDVOICE` (Go) | Auth, tenant, sesi, review, integrasi SIMRS, webhook, audit | Fitur satu paket `internal/features/<f>/`. Kontrak ke AI di `internal/pkg/aiclient/aiclient.go`. Migrasi SQL berurutan di `migrations/` (terakhir `000009`). |
| `FE-MEDVOICE` (Vue 3 + Vite) | Rekam, antrean, tinjau hasil, setujui dan kirim | Tampilan hasil di `src/views/ResultPanel.vue`. Tangkap audio di `src/live/`. |

Alur: **FE** merekam audio dua kanal (dokter dan pasien) → **BE** `consult.pipeline.go` memanggil `ai.Transcribe` per kanal, menggabungkan segmen menurut waktu mulai, lalu `ai.Analyze` → **ai-backend** `analyze.py` mengekstrak butir, memvalidasi, `compose_soap` → BE menyimpan lewat `SaveAnalysis` → FE menampilkan di `ResultPanel.vue` (tab Transkrip, Info Klinis, SOAP, Kode, Jejak Sesi).

### 1.2 Kondisi STT saat ini (fakta dari `app/core/stt.py` dan `config.py`)

- Mesin: faster-whisper. Model bawaan `stt_model = "large-v3-turbo"`. Alternatif `large-v3`.
- Hasil benchmark di `docs/PROGRESS.md` (audio fiktif): **turbo WER 16,04% / CER 12,50%** vs **large-v3 WER 4,28% / CER 1,91%**. Dokumen yang sama menyebut konfigurasi demo memakai `large-v3` (ADR 012), tetapi default kode tetap turbo.
- `BEAM_SIZES = {"": 5, "1": 1, "p": 1, "r": 3}`. Mode `""` = transkrip final unggahan; `"p"` = pratinjau live; `"1"` = finalisasi satu ucapan live. **Final live memakai beam 1.**
- `_recognize` memakai `initial_prompt = MEDICAL_TERMS` dan `hotwords = MEDICAL_TERMS`, yaitu **string yang sama**: daftar istilah dipotong 600 karakter (`", ".join(lexicon.WHISPER_TERMS)[:600]`). Daftar istilah mentah sebagai `initial_prompt` kurang efektif dibanding kalimat Indonesia alami; pemotongan di 600 karakter bisa memenggal istilah.
- `vad_filter=True` dengan parameter bawaan (tidak disetel). Tidak ada `temperature` fallback, `no_speech_threshold`, `compression_ratio_threshold`, atau `repetition_penalty` yang disetel eksplisit.
- `condition_on_previous_text` mengikuti `stt_condition_previous` (default `True`); `stt_split_sentences` default `False`.
- Pasca-proses: `normalize_spoken` (`app/core/numbers.py`) hanya untuk mode `""`; deduplikasi kalimat identik berurutan.
- Kamus: `app/lexicon/` (`awam_medis.json`, `istilah_campuran.json`, `istilah_klinis.json`, `obat_generik.json`, `obat_merek_generik.json`, `singkatan.json`, `whisper_hotwords.json`).
- Kegagalan STT yang sudah tercatat di `docs/PROGRESS.md`: "gatal-gatal" ditulis "datal-datal"; "persen" ditulis "person" (HbA1c 8,2 persen hilang dari ekstraksi).
- Frontend: `src/live/capture.js` (AudioWorklet → PCM16 16 kHz, kirim tiap 100 ms), `detector.js` (deteksi ucapan), `devices.js`, `useRecording.js`, `liveSocket.js`, `public/pcm-worklet.js`. Resampler linear dipakai bila `AudioContext` tidak bisa 16 kHz.
- `stream.py` (WebSocket live): `LIVE_FIRST_BYTES` 0,6 dtk, `LIVE_INTERVAL_BYTES` 0,8 dtk, batas ucapan 15 dtk, kestabilan awalan lewat `Utterance.partial/final`.

### 1.3 Kondisi SOAP saat ini

- `analyze.py` → `compose_soap(items)` membuat **satu kalimat SOAP per butir ekstraksi**. `SECTION` memetakan `keluhan_utama`, `keluhan_lain`, `riwayat`, `alergi` ke **S**.
- Hasilnya daftar kalimat pendek terpisah, tanpa pengelompokan waktu dan tanpa penanda (+)/(−). Bila bagian kosong, isinya `"Tidak disebutkan"`.
- `SOAPSentence`: `section, idx, text, evidence_item_indexes, is_ai_suspicion, flagged`. Tidak ada bidang untuk kelompok waktu.
- Prompt ekstraksi (`prompts/extract_v1.md`, `extract_v2.md`) memaksa `teks` memakai kata dari kutipan; status `dinegasi`, `direncanakan`, `dinyatakan_dokter`, `dilaporkan_pasien`.
- FE (`ResultPanel.vue`) menampilkan tiap kalimat sebagai baris `<textarea>` per seksi; autosimpan lewat `PUT /sessions/{id}/soap` dengan `sentences: [{id, section, text}]`; salin ke papan klip sebagai daftar berbutir `- ...`.

### 1.4 Aturan wajib repo (jangan dilanggar)

Dari `ai-backend/CLAUDE.md` dan `BE-MEDVOICE/CLAUDE.md`:

- Go menangani tenant, otorisasi, konsultasi, audit. Python menangani STT, ekstraksi, validator, SOAP berbukti, terminologi. **Jangan memindahkan logika AI ke Go.**
- Kontrak HTTP/WebSocket dipegang di `BE-MEDVOICE/internal/pkg/aiclient/aiclient.go`. Setiap perubahan enum atau bidang harus diperiksa terhadap migrasi Go dan komponen Vue.
- **Log dan galat hanya memuat metadata operasional.** Jangan merekam audio, kutipan, SOAP, ringkasan, kredensial, atau data pasien di log, audit, atau pesan galat.
- Pakai **contoh fiktif** untuk pengembangan, tes, dan fixture.
- Bahasa: dokumentasi, komentar, pesan ke pengguna = Indonesia. Identifier dan kode galat = Inggris.
- Go: migrasi `NNNNNN_nama.up/.down.sql` berurutan, jangan edit migrasi lama; fitur tidak saling impor; respons lewat `response.Envelope`; error lewat `apperror` (`FEATURE_REASON`); `make swag` bila DTO/anotasi berubah.
- Definisi selesai ai-backend: `make lint typecheck test`. Go: `gofmt -l cmd internal` kosong, `go vet ./...`, `go test -race ./...`. FE: jalankan tes Vitest dan build yang ada.
- Jangan melonggarkan assertion atau menghapus tes agar hijau. Catat hasil dan batas verifikasi di `ai-backend/docs/PROGRESS.md`.
- **Gerbang anti-hafalan (ADR/PROGRESS):** perubahan yang menolong skenario demo tetapi menurunkan skor *validation* ditolak. Contoh yang pernah ditolak: prompt v2 (recall 0,792 → 0,542), kutipan tanya+jawaban utuh (0,813 → 0,771), jendela 20 segmen (0,813 → 0,771), hotword "demam" (STT angka 1,00 → 0,94), `word_timestamps` (mengubah decoding, kalimat hilang/kembar). **Jangan menyetel ke skenario demo.** Ukur pada split validation (`eval/datasets/split30.json`, `gold30_draft.json`, `thresholds.yaml`).

---

## 2. REVISI A — Pertajam penangkapan voice-to-text

### 2.1 Tujuan terukur

Turunkan WER dan CER pada audio percakapan klinis berbahasa Indonesia **bergaya awam** (campuran Indonesia informal, istilah medis, singkatan, angka, satuan), terutama untuk fakta yang dipakai ekstraksi: **angka, satuan, dosis, nama obat, negasi, sisi tubuh, durasi/waktu**. Metrik utama (pakai harness yang sudah ada, `eval/run_stt.py`, `run_eval30.py`, `compare_stt.py`):

1. WER normalisasi dan CER.
2. **Recall angka** dan **recall negasi** (sudah dilaporkan di PROGRESS).
3. Recall istilah medis/obat dari kamus.
4. Faktor waktu nyata (RTF) dan puncak VRAM. Jangan merusak batas latensi live (pratinjau `p`).

Tetapkan **baseline** dulu (jalankan eval sebelum mengubah apa pun), simpan laporan di `eval/reports/` dengan tanggal, lalu bandingkan sesudah tiap perubahan. Satu perubahan per eksperimen supaya sebabnya jelas.

### 2.2 Titik perbaikan, urut dari dampak terbesar

**(a) Model dan dekoding (`app/config.py`, `app/core/stt.py`)**
- Jadikan **`large-v3` default** untuk jalur final (`mode == ""`), karena selisih WER turbo vs large-v3 besar (16,04% vs 4,28%). Pertahankan turbo hanya untuk pratinjau live bila latensi menuntut. Pertimbangkan pemisahan setelan: model final vs model pratinjau. Periksa dampak VRAM (4.831 MiB vs 3.502 MiB) dan waktu.
- Final live memakai `beam_size=1`. Uji **re-transkripsi ucapan final dengan beam 3–5** (mode `r` sudah ada dengan beam 3) dan ukur selisih akurasi vs latensi. Jangan mengorbankan stabilitas awalan di `Utterance`.
- Setel eksplisit parameter dekoding yang kini default: `temperature` fallback (mis. `(0.0, 0.2, 0.4)`), `compression_ratio_threshold`, `log_prob_threshold`, `no_speech_threshold`, `repetition_penalty`/`no_repeat_ngram_size` (untuk kalimat berulang yang kini ditutup dengan dedup manual). Uji tiap nilai, jangan menebak.
- Evaluasi `condition_on_previous_text` (True vs False) pada audio panjang: True bisa menyebar halusinasi, False bisa kehilangan konteks istilah. Putuskan dari data.

**(b) Prompt dan hotword (`stt.py`, `app/lexicon/whisper_hotwords.json`, `lexicon.py`)**
- Pisahkan `initial_prompt` dan `hotwords`. `initial_prompt` = **satu atau dua kalimat Indonesia alami** bernuansa konsultasi (gaya bicara awam, sebutan umum seperti "nggak", "BAB", "kencing", "puskesmas", "tengkuk kaku", angka dan satuan), bukan daftar istilah. `hotwords` = daftar istilah terpilih.
- Hentikan pemotongan buta `[:600]`; pilih istilah berdasar prioritas (obat, satuan, istilah yang terbukti salah dengar) dan jangan memenggal di tengah istilah. Batasi sesuai batas token Whisper.
- Tambahkan istilah yang terbukti gagal: "gatal-gatal", "persen", "HbA1c", nama obat generik dan merek (lihat `obat_*.json`), singkatan (`singkatan.json`).
- **Hati-hati:** hotword "demam" pernah menurunkan skor validation. Setiap penambahan hotword wajib diuji pada split validation.

**(c) VAD dan segmentasi**
- Setel `vad_parameters` (`min_silence_duration_ms`, `speech_pad_ms`, `threshold`) agar kata di awal/akhir ucapan tidak terpotong dan jeda pendek antar-kalimat tidak memecah satu kalimat. Ujikan pada audio dengan jeda lama (ada laporan `audio-30menit-jeda-fiktif`).
- Pecah/gabung segmen dengan hati-hati. `stt_split_sentences` default `False` karena sudah pernah merusak (v2/v3 di PROGRESS). Jangan memakai `word_timestamps`.

**(d) Pasca-koreksi deterministik (`app/core/lexicon.py`, `numbers.py`)**
- Perluas `normalize_spoken` agar juga memperbaiki kesalahan dengar yang berulang dan sudah terdokumentasi: "person/persen", "datal-datal", angka lisan (dua koma lima, sepuluh-lima-puluh), satuan ("mili gram", "em ge", "miligram"), tensi ("seratus dua puluh per delapan puluh"), tanggal/durasi ("tiga hari lalu").
- Koreksi berbasis kamus (`awam_medis.json`, `istilah_campuran.json`) dengan **jarak edit terbatas** dan hanya bila hasil koreksi ada di kamus; jangan mengubah kata yang valid. Tiap aturan koreksi harus punya tes yang gagal sebelum dan lulus sesudah (pola yang sudah dipakai repo: lihat `tests/test_lexicon.py`, `tests/test_numbers.py`).
- Pastikan koreksi **tidak menghapus negasi** dan tidak menukar sisi tubuh.

**(e) Sisi klien (`FE-MEDVOICE/src/live/`)**
- Baca `devices.js` dan `useRecording.js`: periksa `getUserMedia` constraints (`echoCancellation`, `noiseSuppression`, `autoGainControl`, `channelCount`, `sampleRate`). Untuk percakapan dua orang satu mikrofon, `noiseSuppression` dan `autoGainControl` yang agresif bisa merusak konsonan; uji bukan tebak.
- `detector.js`: periksa ambang energi, *hangover*, dan *pre-roll* (potongan awal ucapan yang hilang adalah penyebab umum kata pertama salah). Tambah/ubah tes di `detector.test.js`.
- `makeResampler` memakai interpolasi linear tanpa low-pass; saat `AudioContext` tidak bisa 16 kHz (mis. Firefox), pertimbangkan penyaring anti-aliasing. Ukur dampaknya.
- Tampilkan indikator kualitas input (level terlalu pelan/clipping) bila murah dibuat.

**(f) Jalur BE (`consult.pipeline.go`)**
- Segmen dua kanal digabung urut `StartMs`. Pastikan segmen yang tumpang tindih (dokter dan pasien menyela) tidak membalik urutan tanya-jawab; jangan menambah logika AI di Go, cukup urutan dan metadata.

### 2.3 Tes dan bukti untuk Revisi A

- Tambah tes unit (Python) untuk tiap aturan pasca-koreksi, dan tes `stt` dengan model fixture (gaya `tests/test_stt.py`).
- Jalankan: `uv run --locked --extra stt python -m eval.run_stt …`, `eval/run_eval30.py`, `scripts/compare-stt.ps1`. Bandingkan dengan baseline. Tulis ringkasan tabel (sebelum/sesudah, per metrik) di `docs/PROGRESS.md` dan laporan baru di `eval/reports/`.
- Terima perubahan hanya bila: skor *validation* tidak turun, recall angka/negasi tidak turun, latensi live tetap dalam batas yang ada di `thresholds.yaml`.

---

## 3. REFERENSI — bentuk hasil Subjektif yang diinginkan

Sumber: chat Gemini yang dibagikan pengguna ("Dataset Pelatihan Ekstraksi Rekam Medis — 10 Contoh Transkrip Percakapan Dokter–Pasien & Subjektif (SOAP)"). Tautan: `https://share.gemini.google/rvNb7MKfiGnd`. Isinya 10 kasus; tiap kasus memuat **transkrip percakapan** (Dokter/Pasien, bahasa Indonesia awam) lalu **"HASIL SUBJEKTIF (S) — FORMAT SOAP"**. Saya membaca Kasus 1 dan 2 secara langsung; pola di bawah konsisten. **Bila kamu bisa membuka tautan itu, baca kesepuluh kasus dan jadikan semuanya set uji (lihat §5.3); bila tidak bisa, pakai dua contoh di bawah sebagai standar.**

### 3.1 Ciri bentuk (spesifikasi yang harus ditiru)

1. **Narasi kronologis per periode waktu**, bukan daftar kalimat lepas. Tiap periode = satu blok berjudul relatif terhadap hari masuk, **urut dari yang paling lama ke yang terbaru**:
   - "5 Tahun Sebelum Masuk Rumah Sakit"
   - "3 Hari Sebelum Masuk Rumah Sakit"
   - "4 Hari Sebelum Masuk Rumah Sakit"
   - "Hari Masuk Rumah Sakit" (selalu terakhir; memuat keluhan saat datang, termasuk "2 jam sebelum masuk")
2. **Kalimat naratif orang ketiga**: "Pasien mengeluhkan …", "Pasien periksa ke puskesmas …", "Pasien datang ke IGD karena …". Bahasa baku, bukan kutipan mentah ("nggak" → "tidak"), tetapi **istilah awam yang bermakna klinis dipertahankan atau dibakukan secukupnya** ("BAB dbn, BAK lancar warna kuning pekat").
3. **Penanda polaritas inline**: **(+)** setelah gejala/faktor yang **ada**, **(−)** setelah yang **disangkal secara eksplisit**. Penanda mengikuti frasa yang bersangkutan, bukan di akhir paragraf.
4. **Negatif pertinent ikut ditulis**, bukan dibuang: "Sesak napas (-), berdebar-debar (-), demam (-), batuk (-)", "Riwayat diabetes mellitus (-), kolesterol tinggi (-), penyakit jantung (-), merokok (-)".
5. **Karakteristik gejala dipadatkan**: onset, lokasi, sifat, penjalaran, durasi, faktor yang memperberat/meringankan ("nyeri menjalar ke bahu kiri (+) dan rahang bawah (+), nyeri menetap (+), membaik dengan istirahat (-)"; "durasi 5–10 menit, membaik dengan istirahat (+)").
6. **Riwayat obat dan kepatuhan** masuk di periode relevan: "diberi obat Amlodipine 5 mg diminum 1 kali sehari malam hari. Minum obat rutin (-), hanya diminum jika tengkuk kaku (+) atau kepala pusing (+)".
7. **Penyakit dahulu/keluarga/kebiasaan** dituliskan dengan penanda yang sama dan ditempatkan di periode asalnya (mis. hipertensi sejak 5 tahun lalu).
8. Tidak ada diagnosis, tidak ada angka/obat/fakta baru yang tidak ada di percakapan.

### 3.2 Contoh baku (dipakai sebagai fixture; fiktif)

**Kasus 1 (nyeri dada).** Transkrip ringkas: pasien lama hipertensi, kontrol puskesmas, Amlodipine 5 mg malam, tidak rutin; 3 hari lalu pegal di dada saat jalan cepat/naik tangga 5–10 menit, hilang dengan istirahat; hari ini 2 jam lalu nyeri dada kiri seperti tertindih, menjalar ke bahu kiri dan rahang bawah, menetap, keringat dingin, mual.

Keluaran S yang diharapkan:

```
5 Tahun Sebelum Masuk Rumah Sakit
Pasien periksa ke puskesmas dan didiagnosis hipertensi (+), diberi obat Amlodipine 5 mg diminum 1 kali sehari malam hari. Minum obat rutin (-), hanya diminum jika tengkuk kaku (+) atau kepala pusing (+). Riwayat diabetes mellitus (-), kolesterol tinggi (-), penyakit jantung (-), merokok (-).

3 Hari Sebelum Masuk Rumah Sakit
Pasien mengeluhkan rasa tidak nyaman dan pegal di dada tengah (+) saat berjalan cepat atau naik tangga, durasi 5–10 menit, membaik dengan istirahat (+). Sesak napas (-), berdebar-debar (-), demam (-), batuk (-). Pasien hanya kerokan di rumah, minum obat (-).

Hari Masuk Rumah Sakit
Pasien datang ke IGD karena nyeri dada kiri (+) seperti tertindih beban berat yang muncul mendadak sejak 2 jam sebelum masuk rumah sakit saat sedang duduk santai. Nyeri menjalar ke bahu kiri (+) dan rahang bawah (+), nyeri menetap (+), membaik dengan istirahat (-). Keringat dingin (+), mual (+), muntah (-), pusing berputar (-), penurunan kesadaran (-), sesak napas berat (-), bengkak pada kaki (-), BAB BAK dbn.
```

**Kasus 2 (demam).**

```
4 Hari Sebelum Masuk Rumah Sakit
Pasien mengeluhkan demam tinggi mendadak (+), nyeri kepala (+), nyeri retroorbital (+), nyeri sendi dan otot (+). Batuk (-), pilek (-). Pasien mengonsumsi Paracetamol, demam turun sementara lalu naik kembali.

Hari Masuk Rumah Sakit
Pasien datang ke IGD karena badan terasa sangat lemas (+) dan gusi berdarah (+) saat menyikat gigi. Demam mulai menurun (+), mual (+), muntah (+) 2 kali sejak pagi, nyeri ulu hati (+), bintik merah di lengan bawah (+). Mimisan (-), melena (-), batuk (-), pilek (-). Makan dan minum berkurang (+), BAB dbn, BAK lancar warna kuning pekat.
```

> Catatan: contoh di atas disarikan dari referensi; kamu boleh merapikan kata, tetapi **struktur, urutan, penanda (+)/(−), dan kepadatan** harus sama.

---

## 4. REVISI B — Summary pada transkrip

### 4.1 Perilaku

Di tab **Transkrip** (`ResultPanel.vue`, panel `.tr`), tampilkan **kartu "Ringkasan"** di atas gelembung percakapan. Isi: ringkasan percakapan **3–6 kalimat**, bahasa Indonesia baku, orang ketiga, dalam urutan: alasan datang → keluhan dan riwayat penting → temuan/pemeriksaan yang disebut → rencana/obat/edukasi yang disampaikan dokter. Tanpa diagnosis baru dan tanpa saran klinis dari AI. Tandai jelas sebagai **"Ringkasan AI, belum diverifikasi"**; sediakan tombol **Salin**. Ringkasan bersifat bantu-baca; **bukan** bagian SOAP yang dikirim ke SIMRS.

### 4.2 Implementasi lintas-stack

**ai-backend (Python)**
- Prompt baru `app/prompts/summary_v1.md`. Pola sama seperti `extract_*.md`: transkrip diperlakukan sebagai data, bukan instruksi. Skema keluaran JSON terkunci (mis. `{"summary": "...", "points": ["..."]}`) lewat `Provider.generate(prompt, data, schema)`.
- Tambahkan bidang pada kontrak `AnalyzeResult` di `app/api/schemas.py` (mis. `summary: str = ""`, `summary_status: Literal["ok","kosong","gagal"]`). Tetap `Contract` (`extra="forbid"`, `strict=True`).
- **Pagar bukti**: setiap angka, satuan, dan nama obat dalam ringkasan harus muncul di transkrip. Pakai ulang utilitas validator (`app/core/validate.py`: `facts`, `numbers`, `DRUGS`, `UNITS`, `normalize`). Bila gagal, ulangi dengan umpan balik (pola `feedback` di `analyze.extract`); bila tetap gagal, `summary_status="gagal"` dan UI menampilkan "Ringkasan tidak tersedia", **jangan memalsukan**.
- Untuk transkrip panjang, ringkas per jendela lalu ringkas-ulang (map-reduce) memakai `windows()` yang ada; hormati `budget_seconds` dan `AnalysisTimeout`.
- Dukung `FakeProvider` (`app/core/fake.py`) agar tes dan demo tanpa LLM tetap jalan; fallback `manual()` mengisi `summary=""`.
- Tes: `tests/test_analysis.py` dan kontrak di `tests/test_contract.py`.

**BE-MEDVOICE (Go)**
- Perbarui `internal/pkg/aiclient/aiclient.go` (struct `AnalyzeResult` mendapat `Summary`, `SummaryStatus`).
- Migrasi baru **`000010_consult_summary.up/.down.sql`**: simpan ringkasan pada tabel analisis/transkrip yang sesuai (periksa skema `000003_create_consult`). Tanpa mengedit migrasi lama. Ringkasan adalah data klinis: ikut aturan retensi/penghapusan transkrip (`PurgeAfter`) dan **tidak** dicatat di audit atau log.
- `consult.pipeline.go` (`toAnalysis`), `consult.domain.go`, `consult.dto.go`, `consult.repository.go`, `consult.handler.go`: bawa bidang ke respons `GET /sessions/{id}/review` (`review.transcript.summary`). Jalankan `make swag`.
- Tes: `consult.pipeline_test.go`, `consult.service_test.go`, dan tes integrasi (`-tags integration`).

**FE-MEDVOICE (Vue)**
- Komponen baru `src/components/TranscriptSummary.vue` (kartu ringkasan: judul, label "Ringkasan AI", teks, tombol salin, keadaan: memuat / tidak tersedia / kosong). Pakai token gaya di `src/styles/tokens.css`; konsisten dengan `.card`, `.banner`, `.caption`.
- Pasang di panel `.tr` pada `ResultPanel.vue` di atas `.trl`. Aksesibel (landmark/`aria-label`, kontras), responsif (kolom tunggal di bawah 1100 px).
- Tambahkan teks `NOTICE` baru bila perlu (mis. `ringkasan_gagal`).

### 4.3 Kriteria selesai B

Ringkasan muncul untuk sesi baru dengan ringkasan yang setia pada transkrip (tidak ada angka/obat di luar transkrip), keadaan gagal ditangani anggun, tidak ada isi ringkasan di log/audit, dan `swagger` serta tes hijau.

---

## 5. REVISI C — Subjektif (S) seperti referensi

### 5.1 Masalah yang harus diselesaikan

`compose_soap` kini membuat satu kalimat per butir dan tidak mengenal waktu atau polaritas inline. Tujuannya: S berupa **blok per periode waktu, kronologis, narasi orang ketiga, dengan (+)/(−)** persis seperti §3, **tanpa melanggar sistem bukti** (tiap kalimat tetap menautkan ke butir sumber dan ke segmen transkrip).

### 5.2 Rancangan yang disarankan (boleh disesuaikan bila temuanmu menunjukkan opsi lebih baik; jelaskan alasannya)

**Langkah 1 — Penjangkaran waktu pada butir.**
- Tambahkan bidang waktu relatif pada butir ekstraksi, mis. `onset` dengan nilai terstruktur: `{"nilai": 3, "satuan": "hari" | "jam" | "minggu" | "bulan" | "tahun", "arah": "sebelum_masuk"} | "hari_ini" | "tidak_disebut"`. Ubah `QuoteSelection`/`ClinicalStatement`, `Item` (`schemas.py`), skema JSON ekstraksi, dan contoh di prompt. **Prompt v1 adalah baseline yang lolos validasi; jangan menimpa.** Buat `extract_v3.md` (versi baru, bukan v2 yang pernah ditolak) dan bandingkan lewat harness. Pertahankan aturan yang sudah ada: nilai akhir setelah koreksi, negasi, sisi tubuh, tidak membuat fakta baru.
- Bila pemodelan waktu oleh LLM mengurangi recall ekstraksi, pakai **pengurai deterministik** (regex/aturan di `app/core/numbers.py`) pada `evidence` untuk frasa seperti "tiga hari lalu", "sejak lima tahun", "dua jam sebelum", "tadi pagi", "kemarin", "sejak kemarin". Pilih yang lolos gerbang validasi.
- Tentukan kunci periode: `hari_masuk` (hari ini, termasuk jam-jam sebelum masuk) vs `N satuan sebelum masuk`. Normalisasikan ke hari untuk pengurutan, tetapi **tampilkan satuan aslinya** ("5 Tahun", "3 Hari").

**Langkah 2 — Polaritas.**
- Turunkan (+)/(−) **secara deterministik dari `status`**, bukan dari LLM: `dinegasi` → (−); `dilaporkan_pasien`/`dinyatakan_dokter` pada gejala → (+). `direncanakan` tidak masuk S. Gejala yang *ada* ditandai (+); "membaik dengan istirahat (−)" berarti faktor peredanya disangkal; pastikan frasa negatif seperti "tidak membaik" tidak ditandai (+) karena salah baca.
- Terapkan **pengaman konflik**: `mark_conflicts` sudah menandai butir yang bertentangan; butir `ditandai` tetap tampil dengan penanda "perlu dicek", jangan dibuang diam-diam.

**Langkah 3 — Penyusunan blok narasi (komposer S baru).**
- Fungsi baru di `analyze.py` atau modul baru `app/core/subjective.py`, mis. `compose_subjective(items) -> list[SOAPSentence]`, dipanggil dari `compose_soap` untuk seksi S saja. O, A, P **tidak berubah** (kecuali ada keputusan lain).
- Kelompokkan butir S (`keluhan_utama`, `keluhan_lain`, `riwayat`, `alergi`, dan obat yang **dilaporkan pasien** sebagai riwayat/kepatuhan) menurut periode; urutkan periode dari terlama ke terbaru; `hari_masuk` terakhir.
- Urutan kalimat di tiap blok: (1) konteks/diagnosis lama dan obat, (2) kepatuhan, (3) keluhan utama beserta karakteristiknya (onset, lokasi, sifat, penjalaran, durasi, pemberat/peringan), (4) gejala penyerta positif, (5) negatif pertinent, (6) riwayat penyakit dahulu/keluarga/kebiasaan.
- **Dua mode pembuatan teks; pilih yang lolos evaluasi:**
  - *Deterministik penuh*: templat kalimat per kategori dengan teks butir yang sudah divalidasi (aman, setia, tetapi kaku).
  - *LLM terkendala*: kirim hanya butir berkelompok per periode (dengan `item_index`), minta LLM merangkai kalimat naratif bergaya §3 dengan skema JSON yang mewajibkan tiap kalimat menyebut `item_index` sumbernya; lalu **validasi ulang** (semua angka/obat/negasi/sisi tubuh harus ada di butir sumber; penanda (+)/(−) cocok dengan `status`; tidak ada fakta baru). Bila validasi gagal setelah percobaan ulang, **jatuh ke mode deterministik**. Jangan pernah mengirim kalimat yang gagal pagar bukti.
- Setiap kalimat tetap berisi `evidence_item_indexes` (boleh banyak) supaya tombol "Lihat sumber di transkrip" tetap bekerja; `flagged` bila salah satu butir sumber `ditandai`.
- Bila S kosong, tetap "Tidak disebutkan".

**Langkah 4 — Kontrak dan penyimpanan.**
- `SOAPSentence` (`schemas.py`) tambah `period_label: str = ""` dan `period_order: int = 0` (atau struktur setara). Perbarui `aiclient.go`, `NewSentence`/domain/DTO/repository di fitur `consult`, migrasi **`000011_soap_period.up/.down.sql`** (kolom pada tabel kalimat SOAP; periksa `000003_create_consult` dan `soap` yang sudah ada), `PUT /sessions/{id}/soap` (terima dan simpan `period_label`/`period_order` agar suntingan dokter tidak menghilangkan pengelompokan), dan `make swag`. Jaga kompatibilitas data lama (nilai bawaan kosong).
- Edit dokter pada teks tidak boleh merusak `evidence_item_ids`; pertahankan logika `reconcile` di FE.

**Langkah 5 — Frontend (`ResultPanel.vue`).**
- Seksi S ditampilkan **per blok periode**: judul periode (mis. gaya `h3` kecil, aksen warna seksi S), paragraf naratif di bawahnya, mengikuti tampilan kartu referensi (blok dengan garis aksen di kiri). Seksi O/A/P tetap seperti sekarang.
- Render penanda (+)/(−) sebagai teks (agar tersalin utuh) dengan gaya halus (mis. (+) tebal, (−) abu-abu) **tanpa** mengandalkan warna saja (aksesibilitas). Karena `<textarea>` tidak bisa menata inline, pakai mode baca bergaya (render) + mode sunting (textarea) yang ditukar saat fokus/klik.
- Tombol **Tambah periode** dan **Tambah kalimat** per blok; hapus blok; urutan periode dapat diubah dokter. Autosimpan tetap bekerja.
- `copySoap()` menghasilkan format referensi untuk S: judul periode di baris sendiri, paragraf di bawahnya (bukan daftar berbutir `- `). Seksi lain tetap.
- Perbarui `SubmittedPanel.vue` dan pratinjau SIMRS/adapter (`BE-MEDVOICE/internal/pkg/simrs/*`, `visits.adapter.go`) bila mereka membaca kalimat S per baris: pastikan payload yang dikirim ke SIMRS tetap valid (teks S bisa digabung per periode dengan judul). **Jangan memutus kontrak SIMRS yang ada tanpa memeriksa pemakainya.**

### 5.3 Evaluasi untuk Revisi C (wajib)

1. **Set uji referensi.** Ubah kesepuluh kasus referensi (atau minimal dua di §3.2) menjadi fixture fiktif: transkrip bersegmen + S emas. Simpan di `eval/datasets/` mengikuti `TEMPLATE-NASKAH.md` dan `TEMPLATE-ANOTASI.md`. Catat di `GOLD-CHANGELOG.md`. **Pisahkan** kasus penyetelan dari kasus validasi (anti-hafalan).
2. **Metrik baru** (tambah di `eval/`, mis. `run_subjective.py`): (a) akurasi periode (butir masuk blok yang benar), (b) akurasi urutan kronologis, (c) akurasi polaritas (+/−) terhadap anotasi emas, (d) **tingkat fakta halusinasi** (angka/obat/negasi di S yang tidak ada di transkrip; target 0), (e) kelengkapan negatif pertinent, (f) kepatuhan format (judul periode, narasi orang ketiga, penanda).
3. **Gerbang:** skor ekstraksi *validation* yang ada tidak boleh turun; hasil halusinasi harus 0 pada kasus validasi.
4. Tes unit: `tests/test_subjective.py` baru (pengelompokan, urutan, polaritas, fallback deterministik, S kosong), pembaruan `tests/test_analysis.py`, `test_analyze_regressions.py`, `test_contract.py`, dan `test_validate_rules.py`.

---

## 6. Urutan eksekusi dan penyerahan

1. Baca file yang disebut (§1.2, §1.3, §2.2, §4.2, §5.2). Tambahan yang belum diperiksa dan wajib dibaca: `app/core/validate.py`, `app/core/lexicon.py`, `app/core/numbers.py`, `app/core/llm.py`, `app/core/fake.py`, `app/lexicon/*.json`, `app/prompts/extract_v1.md`, `eval/run_stt.py`, `eval/run_eval30.py`, `eval/thresholds.yaml`, `docs/KEPUTUSAN.md`, `docs/VALIDASI.md`, `BE-MEDVOICE/internal/pkg/aiclient/aiclient.go`, `consult.service.go`, `consult.repository.go`, `consult.dto.go`, migrasi `000003`, `FE-MEDVOICE/src/live/devices.js`, `useRecording.js`, `detector.js`, `src/components/ClinicalItems.vue`, `src/fields.js`, `src/views/SubmittedPanel.vue`.
2. Jalankan baseline (tes dan eval) dan simpan angkanya.
3. Kerjakan **A**, ukur, catat. Lalu **B**. Lalu **C** (paling berisiko; butuh perubahan kontrak lintas tiga repo).
4. Kontrak lintas repo diubah **dalam satu urutan konsisten**: Python (`schemas.py`) → Go (`aiclient.go`, migrasi, DTO, `make swag`) → Vue. Jalankan tes tiap repo setelah tiap lapisan.
5. Jalankan: `make lint typecheck test` (ai-backend), `gofmt -l cmd internal`, `go vet ./...`, `go test -race ./...` (BE), tes dan build FE. Tes integrasi bila PostgreSQL tersedia; bila tidak, katakan apa yang belum dijalankan.
6. Perbarui `ai-backend/docs/PROGRESS.md` (hasil, angka sebelum/sesudah, batas verifikasi), `docs/KEPUTUSAN.md` (ADR baru untuk: model STT final, struktur S berperiode, ringkasan), `MODEL-CARD.md`, dan README bila perintah berubah. Dokumentasi berbahasa Indonesia.
7. Serahkan laporan akhir: apa yang diubah per repo (file), kontrak/migrasi baru, tabel metrik sebelum/sesudah, apa yang **tidak** diverifikasi (mis. tidak ada GPU, tidak ada audio asli, tidak ada PostgreSQL), dan risiko tersisa. **Jangan mengklaim "lebih akurat" tanpa angka.**

---

## 7. Keputusan produk yang perlu dikonfirmasi (kumpulkan, tanyakan sekali di awal)

1. **Label periode "Masuk Rumah Sakit".** Referensi berbasis IGD/rawat inap. Bila MedVoice dipakai juga untuk rawat jalan, apakah labelnya tetap "Hari Masuk Rumah Sakit", atau dibuat dapat diatur per tenant ("Hari Kunjungan")? *Usulan bawaan:* ikuti referensi, siapkan setelan label per tenant.
2. **Model STT final.** Setuju beralih ke `large-v3` untuk jalur final (lebih akurat, lebih berat) dan mempertahankan turbo untuk pratinjau live? Perangkat GPU target dan batas VRAM?
3. **Ringkasan** boleh disunting dokter atau hanya-baca? *Usulan bawaan:* hanya-baca, bisa disalin.
4. **SOAP ke SIMRS.** Format S yang dikirim: satu teks bersambung dengan judul periode, atau tetap daftar kalimat? Periksa kebutuhan SIMRS tujuan.
5. **Referensi penuh.** Apakah kesepuluh kasus di chat referensi boleh dijadikan fixture uji (data fiktif)?

---

## 8. Larangan dan batas

- Jangan menyetel ke skenario demo; jangan menghafal teks uji ke prompt, kamus, atau aturan.
- Jangan membuat AI menghasilkan diagnosis, resep, skor risiko, atau fakta yang tidak ada di percakapan.
- Jangan mencatat isi transkrip, ringkasan, SOAP, atau audio di log, audit, pesan galat, atau telemetri.
- Jangan mengirim data ke layanan jarak jauh; LLM dan STT tetap lokal (`allow_remote_llm` tetap tidak diizinkan).
- Jangan mengedit migrasi lama, jangan melonggarkan atau menghapus tes agar hijau, jangan commit atau push tanpa izin.
- Bila ada konflik antara prompt ini dan `CLAUDE.md` tiap repo, `CLAUDE.md` yang menang.
