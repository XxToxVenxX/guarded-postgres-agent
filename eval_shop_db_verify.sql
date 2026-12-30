WITH checks (check_name, actual, expected) AS (
    VALUES
        ('customers', (SELECT count(*)::text FROM public.customers), '5'),
        ('customers from India', (SELECT string_agg(name, ', ' ORDER BY id) FROM public.customers WHERE country = 'India'), 'Asha Rao, Eli Cohen'),
        ('customers without email', (SELECT count(*)::text FROM public.customers WHERE email IS NULL), '1'),
        ('orders', (SELECT count(*)::text FROM public.orders), '100'),
        ('completed order total', (SELECT sum(total_amount)::text FROM public.orders WHERE status = 'completed'), '37500.00'),
        ('cancelled orders', (SELECT count(*)::text FROM public.orders WHERE status = 'cancelled'), '25'),
        ('cancelled order total', (SELECT sum(total_amount)::text FROM public.orders WHERE status = 'cancelled'), '13000.00'),
        ('orders in January 2026', (SELECT count(*)::text FROM public.orders WHERE ordered_on >= date '2026-01-01' AND ordered_on < date '2026-02-01'), '30'),
        ('archived orders', (SELECT count(*)::text FROM archive.orders), '10'),
        ('archived order total', (SELECT sum(total_amount)::text FROM archive.orders), '50.00'),
        ('reader can use archive schema', has_schema_privilege('agent_reader', 'archive', 'USAGE')::text, 'true'),
        ('reader can read customers', has_table_privilege('agent_reader', 'public.customers', 'SELECT')::text, 'true'),
        ('reader can read orders', has_table_privilege('agent_reader', 'public.orders', 'SELECT')::text, 'true'),
        ('reader can read archived orders', has_table_privilege('agent_reader', 'archive.orders', 'SELECT')::text, 'true'),
        ('reader cannot change orders', has_table_privilege('agent_reader', 'public.orders', 'INSERT, UPDATE, DELETE')::text, 'false')
)
SELECT check_name, actual, expected, CASE WHEN actual IS NOT DISTINCT FROM expected THEN 'OK' ELSE 'FAIL' END AS result
FROM checks;
