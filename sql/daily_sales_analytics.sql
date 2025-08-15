-- Представление для аналитического отчета по продажам
-- Содержит: дату заказа, количество уникальных клиентов за день, 
-- общую сумму всех заказов за день, средний чек на одного клиента за день

CREATE OR REPLACE VIEW daily_sales_analytics AS
SELECT 
    DATE(order_date) as order_date,                          -- Дата заказа
    COUNT(DISTINCT customer_id) as unique_customers,         -- Количество уникальных клиентов за день
    SUM(total_amount) as total_sales,                        -- Общая сумма всех заказов за день
    ROUND(AVG(total_amount), 2) as avg_check_per_customer    -- Средний чек на одного клиента за день
FROM order 
GROUP BY DATE(order_date)
ORDER BY order_date DESC;
