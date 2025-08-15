-- Представление для отчета по среднему количеству заказов на клиента за последние 3 месяца
-- Содержит: ID клиента и среднее количество заказов

CREATE OR REPLACE VIEW customer_avg_orders_3months AS
SELECT 
    customer_id,                                             -- ID клиента
    ROUND(COUNT(order_id) / 3.0, 2) as avg_orders_per_month -- Среднее количество заказов в месяц
FROM "order" 
WHERE order_date >= DATE('now', '-3 months')                -- За последние 3 месяца
GROUP BY customer_id
ORDER BY avg_orders_per_month DESC;                         -- Сортировка по убыванию активности

