BEGIN;

ALTER TABLE submission
    ADD COLUMN IF NOT EXISTS contact_name VARCHAR(150),
    ADD COLUMN IF NOT EXISTS contact_phone VARCHAR(50);

ALTER TABLE change_review
    ADD COLUMN IF NOT EXISTS previous_values JSON,
    ADD COLUMN IF NOT EXISTS new_values JSON;

DO $$
BEGIN
    IF EXISTS (
        SELECT 1
        FROM information_schema.columns
        WHERE table_schema = current_schema()
          AND table_name = 'change_review'
          AND column_name = 'reviewed_by'
    ) THEN
        ALTER TABLE change_review ALTER COLUMN reviewed_by DROP NOT NULL;
    END IF;
END
$$;

ALTER TABLE annual_round DROP CONSTRAINT IF EXISTS round_status;
ALTER TABLE annual_round ADD CONSTRAINT round_status
    CHECK (status IN ('draft', 'active', 'paused', 'completed'));

COMMIT;
