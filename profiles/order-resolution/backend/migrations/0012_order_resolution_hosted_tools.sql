CREATE TABLE order_resolution_hosted_tool_runs (
    binding_id UUID PRIMARY KEY,
    run_id UUID NOT NULL UNIQUE,
    case_id UUID NOT NULL UNIQUE REFERENCES wf_cases (id),
    tenant_id TEXT NOT NULL,
    subject_id TEXT NOT NULL,
    conversation_id TEXT NOT NULL CHECK (length(conversation_id) BETWEEN 1 AND 512),
    channel TEXT NOT NULL CHECK (channel = 'foundry-responses'),
    purpose TEXT NOT NULL CHECK (purpose = 'order-tool-read'),
    scopes JSONB NOT NULL CHECK (jsonb_typeof(scopes) = 'array'),
    roles JSONB NOT NULL CHECK (jsonb_typeof(roles) = 'array'),
    issued_at TIMESTAMPTZ NOT NULL,
    expires_at TIMESTAMPTZ NOT NULL,
    platform_user_id TEXT CHECK (length(platform_user_id) BETWEEN 1 AND 512),
    platform_session_id TEXT CHECK (length(platform_session_id) BETWEEN 1 AND 512),
    platform_call_id TEXT CHECK (length(platform_call_id) BETWEEN 1 AND 512),
    revoked_at TIMESTAMPTZ,
    FOREIGN KEY (tenant_id, case_id)
        REFERENCES order_demo_case_orders (tenant_id, case_id),
    CHECK (expires_at > issued_at AND expires_at <= issued_at + INTERVAL '5 minutes'),
    CHECK (revoked_at IS NULL OR revoked_at >= issued_at),
    CHECK (
        (platform_user_id IS NULL AND platform_session_id IS NULL AND platform_call_id IS NULL)
        OR
        (platform_user_id IS NOT NULL AND platform_session_id IS NOT NULL AND platform_call_id IS NOT NULL)
    )
);

CREATE FUNCTION order_resolution_guard_tool_run() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
    IF TG_OP = 'DELETE' THEN
        RAISE EXCEPTION 'Hosted tool grants cannot be deleted' USING ERRCODE = '23514';
    END IF;
    IF TG_OP = 'INSERT' AND (
        NEW.platform_user_id IS NOT NULL OR NEW.platform_session_id IS NOT NULL
        OR NEW.platform_call_id IS NOT NULL
    ) THEN
        RAISE EXCEPTION 'Hosted tool grants must be claimed after creation' USING ERRCODE = '23514';
    END IF;
    IF TG_OP = 'UPDATE' THEN
        IF ROW(
            NEW.binding_id, NEW.run_id, NEW.case_id, NEW.tenant_id, NEW.subject_id,
            NEW.conversation_id, NEW.channel, NEW.purpose, NEW.scopes, NEW.roles,
            NEW.issued_at, NEW.expires_at
        ) IS DISTINCT FROM ROW(
            OLD.binding_id, OLD.run_id, OLD.case_id, OLD.tenant_id, OLD.subject_id,
            OLD.conversation_id, OLD.channel, OLD.purpose, OLD.scopes, OLD.roles,
            OLD.issued_at, OLD.expires_at
        ) THEN
            RAISE EXCEPTION 'Hosted tool grant authority is immutable' USING ERRCODE = '23514';
        END IF;
        IF OLD.platform_call_id IS NOT NULL AND ROW(
            NEW.platform_user_id, NEW.platform_session_id, NEW.platform_call_id
        ) IS DISTINCT FROM ROW(
            OLD.platform_user_id, OLD.platform_session_id, OLD.platform_call_id
        ) THEN
            RAISE EXCEPTION 'Hosted tool platform claim is immutable' USING ERRCODE = '23514';
        END IF;
        IF OLD.revoked_at IS NOT NULL AND NEW.revoked_at IS DISTINCT FROM OLD.revoked_at THEN
            RAISE EXCEPTION 'Hosted tool revocation is irreversible' USING ERRCODE = '23514';
        END IF;
    END IF;
    PERFORM 1 FROM wf_cases
        WHERE id = NEW.case_id AND tenant_id = NEW.tenant_id AND owner_id = NEW.subject_id;
    IF NOT FOUND THEN
        RAISE EXCEPTION 'Hosted tool grant owner does not match the case' USING ERRCODE = '23503';
    END IF;
    RETURN NEW;
END;
$$;

CREATE TRIGGER order_resolution_tool_run_guard
    BEFORE INSERT OR UPDATE OR DELETE ON order_resolution_hosted_tool_runs
    FOR EACH ROW EXECUTE FUNCTION order_resolution_guard_tool_run();

CREATE TABLE order_resolution_tool_executions (
    execution_id UUID PRIMARY KEY,
    run_id UUID NOT NULL REFERENCES order_resolution_hosted_tool_runs (run_id),
    tool_name TEXT NOT NULL CHECK (tool_name IN ('get_order_summary', 'get_payment_summary')),
    payload JSONB NOT NULL CHECK (
        jsonb_typeof(payload) = 'object' AND octet_length(payload::text) <= 8192
    ),
    payload_digest TEXT NOT NULL CHECK (payload_digest ~ '^[0-9a-f]{64}$'),
    completed_at TIMESTAMPTZ NOT NULL,
    UNIQUE (run_id, tool_name)
);

CREATE FUNCTION order_resolution_guard_tool_execution() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
    RAISE EXCEPTION 'Hosted tool execution receipts are immutable' USING ERRCODE = '23514';
END;
$$;

CREATE TRIGGER order_resolution_tool_execution_guard
    BEFORE UPDATE OR DELETE ON order_resolution_tool_executions
    FOR EACH ROW EXECUTE FUNCTION order_resolution_guard_tool_execution();
