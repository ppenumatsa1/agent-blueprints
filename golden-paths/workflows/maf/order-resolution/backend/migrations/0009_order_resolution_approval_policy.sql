ALTER TABLE order_resolution_proposals ALTER COLUMN reviewer_id DROP NOT NULL;
ALTER TABLE order_resolution_proposals
    ADD COLUMN IF NOT EXISTS approval_mode TEXT NOT NULL DEFAULT 'assigned_reviewer';
ALTER TABLE order_resolution_proposals
    ADD COLUMN IF NOT EXISTS approval_policy_version INTEGER NOT NULL DEFAULT 1;

DO $$
DECLARE
    principal_kind_definition TEXT;
BEGIN
    IF NOT EXISTS (
        SELECT 1 FROM pg_constraint
        WHERE conrelid = 'order_resolution_proposals'::regclass
            AND conname = 'order_resolution_proposals_approval_mode_check'
    ) THEN
        ALTER TABLE order_resolution_proposals
            ADD CONSTRAINT order_resolution_proposals_approval_mode_check
            CHECK (approval_mode IN ('assigned_reviewer', 'app_users'));
    END IF;
    IF NOT EXISTS (
        SELECT 1 FROM pg_constraint
        WHERE conrelid = 'order_resolution_proposals'::regclass
            AND conname = 'order_resolution_proposals_approval_policy_version_check'
    ) THEN
        ALTER TABLE order_resolution_proposals
            ADD CONSTRAINT order_resolution_proposals_approval_policy_version_check
            CHECK (approval_policy_version = 1);
    END IF;
    IF NOT EXISTS (
        SELECT 1 FROM pg_constraint
        WHERE conrelid = 'order_resolution_proposals'::regclass
            AND conname = 'order_resolution_proposals_reviewer_policy_check'
    ) THEN
        ALTER TABLE order_resolution_proposals
            ADD CONSTRAINT order_resolution_proposals_reviewer_policy_check CHECK (
                (approval_mode = 'assigned_reviewer' AND reviewer_id IS NOT NULL)
                OR (approval_mode = 'app_users' AND reviewer_id IS NULL)
            );
    END IF;
    SELECT pg_get_constraintdef(oid) INTO principal_kind_definition
    FROM pg_constraint
    WHERE conrelid = 'order_resolution_hosted_bindings'::regclass
        AND conname = 'order_resolution_hosted_bindings_principal_kind_check';
    IF principal_kind_definition IS NULL THEN
        ALTER TABLE order_resolution_hosted_bindings
            ADD CONSTRAINT order_resolution_hosted_bindings_principal_kind_check
            CHECK (principal_kind IN ('owner', 'reviewer', 'approver'));
    ELSIF principal_kind_definition =
        'CHECK ((principal_kind = ANY (ARRAY[''owner''::text, ''reviewer''::text])))' THEN
        ALTER TABLE order_resolution_hosted_bindings
            DROP CONSTRAINT order_resolution_hosted_bindings_principal_kind_check;
        ALTER TABLE order_resolution_hosted_bindings
            ADD CONSTRAINT order_resolution_hosted_bindings_principal_kind_check
            CHECK (principal_kind IN ('owner', 'reviewer', 'approver'));
    ELSIF principal_kind_definition <>
        'CHECK ((principal_kind = ANY (ARRAY[''owner''::text, ''reviewer''::text, ''approver''::text])))' THEN
        RAISE EXCEPTION 'Hosted principal kind constraint has unexpected definition';
    END IF;
END;
$$;
