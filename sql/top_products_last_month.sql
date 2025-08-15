-- Представление для отчета Топ-3 продукта по продажам за последний месяц
-- Содержит: ID продукта и сумму продаж

CREATE OR REPLACE VIEW top_products_last_month AS
SELECT 
    oi.product_id,                                           -- ID продукта
    SUM(oi.quantity * oi.price) as total_sales              -- Сумма продаж
FROM order_items oi
JOIN "order" o ON oi.order_id = o.order_id
WHERE o.order_date >= DATE('now', '-1 month')               -- За последний месяц
GROUP BY oi.product_id
ORDER BY total_sales DESC                                   -- Сортировка по убыванию продаж
LIMIT 3;                                                    -- Только топ-3