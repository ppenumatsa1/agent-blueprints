CREATE TABLE order_resolution_checkpoints (
    case_id UUID NOT NULL REFERENCES wf_cases(id),
    checkpoint_id TEXT NOT NULL,
    workflow_name TEXT NOT NULL,
    payload TEXT NOT NULL,
    hosted_request_id TEXT,
    review_invocation_digest TEXT,
    PRIMARY KEY (case_id, checkpoint_id),
    UNIQUE (case_id, hosted_request_id)
);

CREATE INDEX order_resolution_checkpoints_workflow
    ON order_resolution_checkpoints (case_id, workflow_name, checkpoint_id);
