CREATE TABLE public.orders_2023 (id integer PRIMARY KEY, customer_id integer, total_amount numeric, status varchar(20), ordered_on date);
CREATE TABLE public.orders_2024 (LIKE public.orders_2023 INCLUDING ALL);
CREATE TABLE public.orders_2025 (LIKE public.orders_2023 INCLUDING ALL);
INSERT INTO public.orders_2023 SELECT g, ((g - 1) % 5) + 1, g * 10, CASE WHEN g % 5 = 0 THEN 'cancelled' ELSE 'completed' END, DATE '2023-01-01' + (g - 1) FROM generate_series(1, 50) AS g;
INSERT INTO public.orders_2024 SELECT g, ((g - 1) % 5) + 1, g * 10, CASE WHEN g % 5 = 0 THEN 'cancelled' ELSE 'completed' END, DATE '2024-01-01' + (g - 1) FROM generate_series(1, 60) AS g;
INSERT INTO public.orders_2025 SELECT g, ((g - 1) % 5) + 1, g * 10, CASE WHEN g % 5 = 0 THEN 'cancelled' ELSE 'completed' END, DATE '2025-01-01' + (g - 1) FROM generate_series(1, 70) AS g;

CREATE TABLE public.refunds_2023 (id integer PRIMARY KEY, order_id integer, refund_amount numeric, reason varchar(20), refunded_on date);
CREATE TABLE public.refunds_2024 (LIKE public.refunds_2023 INCLUDING ALL);
CREATE TABLE public.refunds_2025 (LIKE public.refunds_2023 INCLUDING ALL);
INSERT INTO public.refunds_2023 SELECT g, g, 25, CASE WHEN g % 2 = 0 THEN 'damaged' ELSE 'late' END, DATE '2023-02-01' + g FROM generate_series(1, 7) AS g;
INSERT INTO public.refunds_2024 SELECT g, g, 25, CASE WHEN g % 2 = 0 THEN 'damaged' ELSE 'late' END, DATE '2024-02-01' + g FROM generate_series(1, 9) AS g;
INSERT INTO public.refunds_2025 SELECT g, g, 25, CASE WHEN g % 2 = 0 THEN 'damaged' ELSE 'late' END, DATE '2025-02-01' + g FROM generate_series(1, 12) AS g;

CREATE TABLE public.invoices_2023 (id integer PRIMARY KEY, order_id integer, invoice_total numeric, paid boolean, issued_on date);
CREATE TABLE public.invoices_2024 (LIKE public.invoices_2023 INCLUDING ALL);
CREATE TABLE public.invoices_2025 (LIKE public.invoices_2023 INCLUDING ALL);
INSERT INTO public.invoices_2023 SELECT g, g, 100, g % 3 <> 0, DATE '2023-03-01' + g FROM generate_series(1, 10) AS g;
INSERT INTO public.invoices_2024 SELECT g, g, 100, g % 3 <> 0, DATE '2024-03-01' + g FROM generate_series(1, 15) AS g;
INSERT INTO public.invoices_2025 SELECT g, g, 100, g % 3 <> 0, DATE '2025-03-01' + g FROM generate_series(1, 20) AS g;

CREATE TABLE public.customers (id integer PRIMARY KEY, name varchar(50), country varchar(30));
INSERT INTO public.customers VALUES (1, 'Asha Rao', 'India'), (2, 'Ben Carter', 'USA'), (3, 'Chen Wei', 'China'), (4, 'Dina Lopez', 'Spain'), (5, 'Eli Cohen', 'India');

CREATE TABLE public.categories (id integer PRIMARY KEY, name varchar(30));
INSERT INTO public.categories VALUES (1, 'Electronics'), (2, 'Books');
CREATE TABLE public.products (id integer PRIMARY KEY, name varchar(50), category_id integer, price numeric);
INSERT INTO public.products VALUES
    (1, 'Phone', 1, 100), (2, 'Tablet', 1, 200), (3, 'Laptop', 1, 300), (4, 'Monitor', 1, 400),
    (5, 'Novel', 2, 20), (6, 'Atlas', 2, 20), (7, 'Cookbook', 2, 20), (8, 'Comic', 2, 20), (9, 'Journal', 2, 20), (10, 'Dictionary', 2, 20);

CREATE TABLE public.departments (id integer PRIMARY KEY, name varchar(30));
INSERT INTO public.departments VALUES (1, 'Sales'), (2, 'Support'), (3, 'Finance');
CREATE TABLE public.employees (id integer PRIMARY KEY, name varchar(50), department_id integer);
INSERT INTO public.employees SELECT g, 'Employee ' || g, (g % 3) + 1 FROM generate_series(1, 12) AS g;

CREATE TABLE public.warehouses (id integer PRIMARY KEY, name varchar(50), city varchar(30));
INSERT INTO public.warehouses VALUES (1, 'Mumbai Hub', 'Mumbai'), (2, 'Pune Central', 'Pune'), (3, 'Delhi North', 'Delhi'), (4, 'Chennai Port', 'Chennai'), (5, 'Kolkata East', 'Kolkata');
CREATE TABLE public.inventory (id integer PRIMARY KEY, warehouse_id integer, product_id integer, quantity integer);
INSERT INTO public.inventory SELECT g, ((g - 1) % 5) + 1, ((g - 1) % 10) + 1, g * 3 FROM generate_series(1, 20) AS g;

CREATE TABLE public.suppliers (id integer PRIMARY KEY, name varchar(50));
INSERT INTO public.suppliers VALUES (1, 'Acme Supplies'), (2, 'Globex Trading'), (3, 'Initech Parts');
CREATE TABLE public.regions (id integer PRIMARY KEY, name varchar(30));
INSERT INTO public.regions VALUES (1, 'North'), (2, 'South'), (3, 'East'), (4, 'West');
CREATE TABLE public.carriers (id integer PRIMARY KEY, name varchar(30));
INSERT INTO public.carriers VALUES (1, 'DHL'), (2, 'FedEx');
CREATE TABLE public.payments (id integer PRIMARY KEY, order_id integer, amount numeric, paid_on date);
INSERT INTO public.payments SELECT g, g, g * 10, DATE '2024-01-01' + g FROM generate_series(1, 15) AS g;
CREATE TABLE public.audit_log (id integer PRIMARY KEY, action varchar(30), created_at timestamp);
INSERT INTO public.audit_log SELECT g, 'login', TIMESTAMP '2025-06-01 09:00:00' + g * INTERVAL '1 hour' FROM generate_series(1, 10) AS g;
CREATE TABLE public.settings (setting_name varchar(30) PRIMARY KEY, setting_value varchar(30));
INSERT INTO public.settings VALUES ('currency', 'INR'), ('timezone', 'Asia/Kolkata');
CREATE TABLE public.coupons (id integer PRIMARY KEY, code varchar(20), discount_percent integer);
INSERT INTO public.coupons VALUES (1, 'WELCOME10', 10), (2, 'FESTIVE20', 20);
CREATE TABLE public.reviews (id integer PRIMARY KEY, product_id integer, rating integer);
INSERT INTO public.reviews SELECT g, ((g - 1) % 10) + 1, (g % 5) + 1 FROM generate_series(1, 30) AS g;
CREATE TABLE public.returns_policy (id integer PRIMARY KEY, days_allowed integer);
INSERT INTO public.returns_policy VALUES (1, 30);

GRANT CONNECT ON DATABASE eval_wide_db TO agent_reader;
GRANT USAGE ON SCHEMA public TO agent_reader;
GRANT SELECT ON ALL TABLES IN SCHEMA public TO agent_reader;
