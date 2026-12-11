ALTER TABLE consult.transcript
    DROP CONSTRAINT IF EXISTS transcript_summary_status_check,
    DROP COLUMN IF EXISTS summary_status,
    DROP COLUMN IF EXISTS summary;