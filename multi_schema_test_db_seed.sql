BEGIN;

CREATE SCHEMA archive;
CREATE SCHEMA sales;

CREATE TABLE public.customers (
    id serial PRIMARY KEY,
    email varchar(255),
    created_at timestamp NOT NULL DEFAULT now()
);

CREATE VIEW public.customer_view AS
SELECT id FROM public.customers;

CREATE TABLE sales.orders (
    id serial PRIMARY KEY,
    customer_id integer
);

CREATE TABLE archive.orders (
    id integer,
    archived_at timestamp
);

INSERT INTO public.customers (id, email)
VALUES
    (1, 'a@example.com'),
    (2, 'b@example.com'),
    (3, NULL);

INSERT INTO sales.orders (id, customer_id)
SELECT series_number, (series_number % 3) + 1
FROM generate_series(1, 120) AS series_number;

SELECT setval(pg_get_serial_sequence('public.customers', 'id'), (SELECT max(id) FROM public.customers));
SELECT setval(pg_get_serial_sequence('sales.orders', 'id'), (SELECT max(id) FROM sales.orders));

DO $$
BEGIN
    EXECUTE format('GRANT CONNECT ON DATABASE %I TO agent_reader', current_database());
END
$$;
GRANT USAGE ON SCHEMA public, archive, sales TO agent_reader;
GRANT SELECT ON public.customers, public.customer_view, sales.orders, archive.orders TO agent_reader;

COMMIT;
