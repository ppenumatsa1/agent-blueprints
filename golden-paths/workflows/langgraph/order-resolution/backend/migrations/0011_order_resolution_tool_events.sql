-- Version 3 clients can consume typed tool observations; older clients filter them.
ALTER TABLE order_resolution_events
    DROP CONSTRAINT IF EXISTS order_resolution_events_event_type_v2_check;

ALTER TABLE order_resolution_events
    ADD CONSTRAINT order_resolution_events_event_type_v2_check CHECK (
        event_type IN (
            'case.created', 'case.status', 'decision.recorded', 'effect.status',
            'step.observed', 'executor.observed', 'decision.denied', 'tool.observed'
        )
    );
