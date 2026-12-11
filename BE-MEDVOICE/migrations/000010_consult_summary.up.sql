-- Ringkasan transkrip (Revisi B): bantu baca dokter, bukan bagian SOAP, tidak dikirim ke SIMRS.
-- Data klinis: ikut retensi transkrip (dikosongkan saat purge) dan tidak pernah dicatat di log atau audit.
ALTER TABLE consult.transcript
    ADD COLUMN summary        text,                                   -- SENSITIF: jangan di-log
    ADD COLUMN summary_status text NOT NULL DEFAULT 'nonaktif',
    ADD CONSTRAINT transcript_summary_status_check CHECK (summary_status IN ('ok','kosong','gagal','nonaktif'));