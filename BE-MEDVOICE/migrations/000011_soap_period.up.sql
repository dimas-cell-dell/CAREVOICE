-- Subjektif per periode (Revisi C): judul periode dan urutannya untuk kalimat seksi S.
-- Data lama tetap sah dengan nilai bawaan kosong/0 (ditampilkan sebagai satu blok tanpa judul).
ALTER TABLE consult.soap_sentence
    ADD COLUMN period_label text    NOT NULL DEFAULT '',
    ADD COLUMN period_order integer NOT NULL DEFAULT 0,
    ADD CONSTRAINT soap_sentence_period_check CHECK (
        period_order BETWEEN 0 AND 50
        AND char_length(period_label) <= 80
        AND (section = 'S' OR (period_label = '' AND period_order = 0))
    );