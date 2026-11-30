-- Observations are not business state, approvals, or native checkpoints.
CREATE TABLE IF NOT EXISTS order_resolution_observation_schema (
    version INTEGER PRIMARY KEY CHECK (version = 1),
    enabled_at TIMESTAMPTZ NOT NULL DEFAULT clock_timestamp()
);
INSERT INTO order_resolution_observation_schema (version) VALUES (1)
    ON CONFLICT (version) DO NOTHING;

CREATE TABLE IF NOT EXISTS order_resolution_observation_batches (
    batch_id UUID PRIMARY KEY,
    case_id UUID NOT NULL REFERENCES wf_cases(id),
    invocation_id UUID NOT NULL,
    phase TEXT NOT NULL CHECK (phase IN ('start', 'resume')),
    capture_status TEXT NOT NULL CHECK (capture_status IN ('recording', 'complete', 'incomplete')),
    request_digest TEXT NOT NULL CHECK (request_digest ~ '^[0-9a-f]{64}$'),
    received_at TIMESTAMPTZ NOT NULL DEFAULT clock_timestamp()
);

CREATE TABLE IF NOT EXISTS order_resolution_observations (
    event_id UUID PRIMARY KEY,
    case_id UUID NOT NULL REFERENCES wf_cases(id),
    invocation_id UUID NOT NULL,
    stage_instance_id UUID NOT NULL,
    phase TEXT NOT NULL CHECK (phase IN ('start', 'resume')),
    stage TEXT NOT NULL CHECK (
        stage IN ('authorization', 'policy', 'proposal', 'approval', 'effect', 'persistence')
    ),
    state TEXT NOT NULL CHECK (state IN ('started', 'succeeded', 'failed')),
    created_at TIMESTAMPTZ NOT NULL,
    event_digest TEXT NOT NULL CHECK (event_digest ~ '^[0-9a-f]{64}$'),
    body JSONB NOT NULL,
    received_at TIMESTAMPTZ NOT NULL DEFAULT clock_timestamp(),
    UNIQUE (case_id, stage_instance_id, state)
);

CREATE INDEX IF NOT EXISTS order_resolution_observations_history
    ON order_resolution_observations (case_id, created_at DESC, event_id DESC);
CREATE INDEX IF NOT EXISTS order_resolution_observation_invocations
    ON order_resolution_observation_batches (case_id, invocation_id);

CREATE OR REPLACE FUNCTION order_resolution_observation_immutable()
RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
    RAISE EXCEPTION 'Workflow observations are append-only';
END;
$$;

DO $$
BEGIN
    IF NOT EXISTS (SELECT 1 FROM pg_trigger
        WHERE tgrelid = 'order_resolution_observations'::regclass
            AND tgname = 'order_resolution_observations_immutable') THEN
        CREATE TRIGGER order_resolution_observations_immutable
            BEFORE UPDATE OR DELETE ON order_resolution_observations
            FOR EACH ROW EXECUTE FUNCTION order_resolution_observation_immutable();
    END IF;
    IF NOT EXISTS (SELECT 1 FROM pg_trigger
        WHERE tgrelid = 'order_resolution_observation_batches'::regclass
            AND tgname = 'order_resolution_observation_batches_immutable') THEN
        CREATE TRIGGER order_resolution_observation_batches_immutable
            BEFORE UPDATE OR DELETE ON order_resolution_observation_batches
            FOR EACH ROW EXECUTE FUNCTION order_resolution_observation_immutable();
    END IF;
END;
$$;
