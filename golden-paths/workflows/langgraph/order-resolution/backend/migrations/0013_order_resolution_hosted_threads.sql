CREATE TABLE IF NOT EXISTS order_resolution_hosted_threads (
    case_id uuid PRIMARY KEY REFERENCES order_resolution_hosted_bindings(case_id),
    conversation_id text NOT NULL UNIQUE,
    thread_id uuid NOT NULL UNIQUE DEFAULT gen_random_uuid(),
    request_id text,
    review_invocation_digest text,
    CONSTRAINT order_resolution_hosted_threads_claim_check CHECK (
        review_invocation_digest IS NULL OR (
            request_id IS NOT NULL AND review_invocation_digest ~ '^[0-9a-f]{64}$'
        )
    )
);
