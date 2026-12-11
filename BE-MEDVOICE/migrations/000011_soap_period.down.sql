ALTER TABLE consult.soap_sentence
    DROP CONSTRAINT IF EXISTS soap_sentence_period_check,
    DROP COLUMN IF EXISTS period_order,
    DROP COLUMN IF EXISTS period_label;