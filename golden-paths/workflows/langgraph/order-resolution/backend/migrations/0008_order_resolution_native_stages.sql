-- Version 2 observation batches add native executor names without changing v1 reads.
ALTER TABLE order_resolution_observations
    DROP CONSTRAINT IF EXISTS order_resolution_observations_stage_check;
ALTER TABLE order_resolution_events
    DROP CONSTRAINT IF EXISTS order_resolution_events_event_type_check;

DO $$
BEGIN
    IF NOT EXISTS (
        SELECT 1 FROM pg_constraint
        WHERE conrelid = 'order_resolution_observations'::regclass
            AND conname = 'order_resolution_observations_stage_v2_check'
    ) THEN
        ALTER TABLE order_resolution_observations
            ADD CONSTRAINT order_resolution_observations_stage_v2_check CHECK (
                stage IN (
                    'authorization', 'policy', 'proposal', 'approval', 'effect', 'persistence',
                    'triage', 'resolution', 'hitl'
                )
            );
    END IF;
    IF NOT EXISTS (
        SELECT 1 FROM pg_constraint
        WHERE conrelid = 'order_resolution_events'::regclass
            AND conname = 'order_resolution_events_event_type_v2_check'
    ) THEN
        ALTER TABLE order_resolution_events
            ADD CONSTRAINT order_resolution_events_event_type_v2_check CHECK (
                event_type IN (
                    'case.created', 'case.status', 'decision.recorded', 'effect.status',
                    'step.observed', 'executor.observed', 'decision.denied'
                )
            );
    END IF;
END;
$$;
