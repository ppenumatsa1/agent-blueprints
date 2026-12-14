-- Positions describe committed application observations, not native checkpoints.
CREATE TABLE IF NOT EXISTS order_resolution_event_schema (
    version INTEGER PRIMARY KEY CHECK (version = 1),
    enabled_at TIMESTAMPTZ NOT NULL DEFAULT clock_timestamp()
);
INSERT INTO order_resolution_event_schema (version) VALUES (1)
    ON CONFLICT (version) DO NOTHING;

-- This row serializes each case's event writers until their transactions commit.
-- It deliberately has no wf_cases foreign key: effect reconciliation can commit
-- on a separate connection while the case row is locked by its caller.
CREATE TABLE IF NOT EXISTS order_resolution_event_heads (
    case_id UUID PRIMARY KEY,
    last_position BIGINT NOT NULL DEFAULT 0 CHECK (last_position >= 0)
);

CREATE TABLE IF NOT EXISTS order_resolution_events (
    case_id UUID NOT NULL REFERENCES order_resolution_event_heads(case_id),
    position BIGINT NOT NULL CHECK (position > 0),
    event_id UUID NOT NULL UNIQUE,
    source_key TEXT NOT NULL CHECK (length(source_key) BETWEEN 1 AND 256),
    event_type TEXT NOT NULL CHECK (
        event_type IN (
            'case.created', 'case.status', 'decision.recorded',
            'effect.status', 'step.observed'
        )
    ),
    body JSONB NOT NULL CHECK (
        jsonb_typeof(body) = 'object' AND octet_length(body::text) <= 2048
    ),
    recorded_at TIMESTAMPTZ NOT NULL DEFAULT clock_timestamp(),
    PRIMARY KEY (case_id, position),
    UNIQUE (case_id, source_key)
);

CREATE OR REPLACE FUNCTION order_resolution_event_immutable()
RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
    RAISE EXCEPTION 'Workflow events are append-only';
END;
$$;

DO $$
BEGIN
    IF NOT EXISTS (SELECT 1 FROM pg_trigger
        WHERE tgrelid = 'order_resolution_events'::regclass
            AND tgname = 'order_resolution_events_immutable') THEN
        CREATE TRIGGER order_resolution_events_immutable
            BEFORE UPDATE OR DELETE ON order_resolution_events
            FOR EACH ROW EXECUTE FUNCTION order_resolution_event_immutable();
    END IF;
END;
$$;
