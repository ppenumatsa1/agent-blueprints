\set ON_ERROR_STOP on
BEGIN;

SELECT set_config('order_resolution.writer_role', :'writer_role', true),
       set_config('order_resolution.reader_role', :'reader_role', true);

DO $$
DECLARE
    reader name := current_setting('order_resolution.reader_role');
    writer name := current_setting('order_resolution.writer_role');
BEGIN
    IF reader = writer OR reader = current_user
        OR NOT EXISTS (
            SELECT 1 FROM pg_roles
            WHERE rolname = reader AND rolcanlogin AND NOT rolsuper AND NOT rolbypassrls
                AND NOT rolcreaterole AND NOT rolcreatedb AND NOT rolreplication
        )
        OR pg_has_role(reader, writer, 'MEMBER')
        OR pg_has_role(reader, current_user, 'MEMBER')
        OR has_schema_privilege(reader, 'public', 'CREATE')
        OR has_database_privilege(reader, current_database(), 'CREATE')
        OR EXISTS (
            SELECT 1
            FROM pg_class c JOIN pg_namespace n ON n.oid = c.relnamespace
            WHERE n.nspname = 'public' AND c.relkind IN ('r', 'p', 'v')
                AND (
                    pg_has_role(reader, c.relowner, 'MEMBER')
                    OR has_table_privilege(reader, c.oid, 'INSERT,UPDATE,DELETE,TRUNCATE,REFERENCES,TRIGGER')
                    OR has_any_column_privilege(reader, c.oid, 'INSERT,UPDATE,REFERENCES')
                    OR (
                        c.relname NOT IN (
                            'wf_cases', 'order_resolution_proposals',
                            'order_resolution_hosted_decision_intents',
                            'order_resolution_hosted_bindings', 'order_demo_case_orders',
                            'order_demo_orders', 'order_demo_customers', 'order_demo_payments'
                        )
                        AND has_any_column_privilege(reader, c.oid, 'SELECT')
                    )
                )
        )
    THEN
        RAISE EXCEPTION 'Business reader must be a separate login without inherited write, ownership, or unrelated read access.';
    END IF;
END $$;

GRANT CONNECT ON DATABASE :"database_name" TO :"writer_role", :"reader_role";
GRANT USAGE ON SCHEMA public TO :"writer_role", :"reader_role";

GRANT SELECT ON
    public.wf_cases, public.order_resolution_proposals,
    public.order_resolution_hosted_decision_intents, public.order_resolution_hosted_bindings,
    public.order_demo_case_orders, public.order_demo_orders,
    public.order_demo_customers, public.order_demo_payments
TO :"reader_role";

GRANT SELECT ON
    public.alembic_version, public.order_resolution_event_schema,
    public.order_resolution_observation_schema, public.order_demo_orders,
    public.order_demo_customers, public.order_demo_payments
TO :"writer_role";

GRANT SELECT, INSERT ON
    public.wf_decisions, public.wf_audit, public.wf_action_ledger,
    public.order_resolution_requests, public.order_resolution_decisions,
    public.order_resolution_synthetic_effects, public.order_resolution_actions,
    public.order_resolution_audit, public.order_resolution_events,
    public.order_demo_case_orders, public.order_resolution_observation_batches,
    public.order_resolution_observations, public.order_resolution_hosted_decision_intents,
    public.order_resolution_tool_executions
TO :"writer_role";

GRANT SELECT, INSERT, UPDATE ON
    public.wf_cases, public.order_resolution_proposals, public.order_resolution_effects,
    public.order_resolution_event_heads, public.order_resolution_hosted_operations,
    public.order_resolution_hosted_bindings, public.order_resolution_hosted_tool_runs,
    public.order_resolution_checkpoints
TO :"writer_role";

COMMIT;
