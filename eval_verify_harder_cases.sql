SELECT
    count(*) FILTER (WHERE shipped_at >= '2026-02-01' AND shipped_at < '2026-03-01') AS february_shipments,
    count(*) FILTER (WHERE shipped_at >= '2026-03-01' AND shipped_at < '2026-04-01') AS march_shipments
FROM public.shipments;

SELECT carrier, count(*) FROM public.shipments GROUP BY carrier ORDER BY carrier;

SELECT count(*) AS shipments_to_india
FROM public.shipments s
JOIN public.orders o ON o.id = s.order_id
JOIN public.customers c ON c.id = o.customer_id
WHERE c.country = 'India';

SELECT avg(o.total_amount) AS average_shipped_order_value
FROM public.shipments s
JOIN public.orders o ON o.id = s.order_id;

SELECT count(*) AS archived_duplicates FROM archive.orders WHERE archived_reason = 'duplicate';

SELECT sum(o.total_amount) AS february_shipped_order_value
FROM public.shipments s
JOIN public.orders o ON o.id = s.order_id
WHERE s.shipped_at >= '2026-02-01' AND s.shipped_at < '2026-03-01';

SELECT count(*) AS completed_orders FROM public.orders WHERE status = 'completed';
