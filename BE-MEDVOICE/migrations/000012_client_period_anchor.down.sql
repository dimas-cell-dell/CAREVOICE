ALTER TABLE tenant.client
    DROP CONSTRAINT IF EXISTS client_soap_period_anchor_check,
    DROP COLUMN IF EXISTS soap_period_anchor;