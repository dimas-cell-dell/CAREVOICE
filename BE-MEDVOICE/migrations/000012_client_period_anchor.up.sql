-- Jangkar judul periode Subjektif per RS (Revisi C), mis. "Masuk Rumah Sakit" -> "Hari Masuk Rumah Sakit".
-- NULL = bawaan aplikasi ("Masuk Rumah Sakit"). Bukan data pasien.
ALTER TABLE tenant.client
    ADD COLUMN soap_period_anchor text,
    ADD CONSTRAINT client_soap_period_anchor_check CHECK (
        soap_period_anchor IS NULL OR soap_period_anchor ~ '^[A-Za-z][A-Za-z ]{2,59}$'
    );