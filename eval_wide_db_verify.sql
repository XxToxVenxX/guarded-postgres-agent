SELECT count(*) AS orders_2024 FROM public.orders_2024;
SELECT count(*) AS refunds_2023 FROM public.refunds_2023;
SELECT sum(invoice_total) AS invoiced_2025 FROM public.invoices_2025;
SELECT count(*) AS unpaid_invoices_2024 FROM public.invoices_2024 WHERE NOT paid;
SELECT name FROM public.warehouses WHERE city = 'Pune';
SELECT count(*) AS sales_employees FROM public.employees e JOIN public.departments d ON d.id = e.department_id WHERE d.name = 'Sales';
SELECT avg(p.price) AS electronics_average_price FROM public.products p JOIN public.categories c ON c.id = p.category_id WHERE c.name = 'Electronics';
SELECT sum(total_amount) AS cancelled_value_2025 FROM public.orders_2025 WHERE status = 'cancelled';
SELECT count(*) AS table_count FROM information_schema.tables WHERE table_schema = 'public';
