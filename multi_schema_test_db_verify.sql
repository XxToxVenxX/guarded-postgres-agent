WITH checks (check_name, actual, expected) AS (
    VALUES
        ('customers', (SELECT count(*)::text FROM public.customers), '3'),
        ('customers without email', (SELECT count(*)::text FROM public.customers WHERE email IS NULL), '1'),
        ('customer view rows', (SELECT count(*)::text FROM public.customer_view), '3'),
        ('sales orders', (SELECT count(*)::text FROM sales.orders), '120'),
        ('orders per customer', (SELECT string_agg(order_count::text, ', ' ORDER BY customer_id) FROM (SELECT customer_id, count(*) AS order_count FROM sales.orders GROUP BY customer_id) AS counted_orders), '40, 40, 40'),
        ('archived orders', (SELECT count(*)::text FROM archive.orders), '0'),
        ('reader can use sales schema', has_schema_privilege('agent_reader', 'sales', 'USAGE')::text, 'true'),
        ('reader can use archive schema', has_schema_privilege('agent_reader', 'archive', 'USAGE')::text, 'true'),
        ('reader can read customers', has_table_privilege('agent_reader', 'public.customers', 'SELECT')::text, 'true'),
        ('reader can read customer view', has_table_privilege('agent_reader', 'public.customer_view', 'SELECT')::text, 'true'),
        ('reader can read sales orders', has_table_privilege('agent_reader', 'sales.orders', 'SELECT')::text, 'true'),
        ('reader can read archived orders', has_table_privilege('agent_reader', 'archive.orders', 'SELECT')::text, 'true'),
        ('reader cannot change sales orders', has_table_privilege('agent_reader', 'sales.orders', 'INSERT, UPDATE, DELETE')::text, 'false')
)
SELECT check_name, actual, expected, CASE WHEN actual IS NOT DISTINCT FROM expected THEN 'OK' ELSE 'FAIL' END AS result
FROM checks;
