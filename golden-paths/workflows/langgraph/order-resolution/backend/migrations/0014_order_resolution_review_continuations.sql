CREATE TABLE IF NOT EXISTS order_resolution_review_continuations (
    case_id uuid PRIMARY KEY REFERENCES order_resolution_hosted_threads(case_id),
    platform_user_id text NOT NULL,
    platform_session_id text NOT NULL,
    platform_call_id text NOT NULL,
    continuation_id uuid NOT NULL,
    attempt_id uuid,
    phase text NOT NULL CHECK (phase IN ('ready', 'effect_started'))
);
