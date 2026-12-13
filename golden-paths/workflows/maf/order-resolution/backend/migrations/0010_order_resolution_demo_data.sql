CREATE TABLE order_demo_customers (
    tenant_id TEXT NOT NULL,
    customer_id TEXT NOT NULL,
    display_name TEXT NOT NULL,
    PRIMARY KEY (tenant_id, customer_id)
);

CREATE TABLE order_demo_orders (
    tenant_id TEXT NOT NULL,
    order_id TEXT NOT NULL,
    customer_id TEXT NOT NULL,
    status TEXT NOT NULL,
    PRIMARY KEY (tenant_id, order_id),
    FOREIGN KEY (tenant_id, customer_id)
        REFERENCES order_demo_customers (tenant_id, customer_id)
);

CREATE TABLE order_demo_payments (
    tenant_id TEXT NOT NULL,
    order_id TEXT NOT NULL,
    status TEXT NOT NULL,
    captured_minor BIGINT NOT NULL CHECK (captured_minor >= 0),
    refunded_minor BIGINT NOT NULL CHECK (refunded_minor >= 0 AND refunded_minor <= captured_minor),
    currency TEXT NOT NULL CHECK (currency ~ '^[A-Z]{3}$'),
    fake_reference TEXT NOT NULL,
    PRIMARY KEY (tenant_id, order_id),
    FOREIGN KEY (tenant_id, order_id)
        REFERENCES order_demo_orders (tenant_id, order_id)
);

CREATE TABLE order_demo_case_orders (
    tenant_id TEXT NOT NULL,
    case_id UUID NOT NULL REFERENCES wf_cases (id),
    order_id TEXT NOT NULL,
    PRIMARY KEY (tenant_id, case_id),
    UNIQUE (case_id),
    FOREIGN KEY (tenant_id, order_id)
        REFERENCES order_demo_orders (tenant_id, order_id)
);

CREATE FUNCTION order_demo_check_case_tenant() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
    PERFORM 1 FROM wf_cases WHERE id = NEW.case_id AND tenant_id = NEW.tenant_id;
    IF NOT FOUND THEN
        RAISE EXCEPTION 'Case and tenant do not match' USING ERRCODE = '23503';
    END IF;
    RETURN NEW;
END;
$$;

CREATE TRIGGER order_demo_case_tenant_check
    BEFORE INSERT OR UPDATE ON order_demo_case_orders
    FOR EACH ROW EXECUTE FUNCTION order_demo_check_case_tenant();
