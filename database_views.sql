-- Представления для базы данных - анализ продаж

-- ============================================================================
-- 2.1. Аналитический отчет по продажам
-- Содержит: дату заказа, количество уникальных клиентов, общую сумму, средний чек
-- ============================================================================

CREATE VIEW daily_sales_report AS
SELECT 
    order_date,
    COUNT(DISTINCT customer_id) as unique_customers,
    SUM(total_amount) as total_sales,
    ROUND(SUM(total_amount) / COUNT(DISTINCT customer_id), 2) as avg_check_per_customer
FROM orders
GROUP BY order_date
ORDER BY order_date DESC;

-- ============================================================================
-- 2.2. Топ-3 продукта по продажам за последний месяц
-- Содержит: ID продукта, сумму продаж
-- ============================================================================

CREATE VIEW top_3_products_last_month AS
SELECT 
    oi.product_id,
    SUM(oi.quantity * oi.unit_price) as total_sales
FROM order_items oi
JOIN orders o ON oi.order_id = o.order_id
WHERE o.order_date >= DATE_SUB(CURDATE(), INTERVAL 1 MONTH)
GROUP BY oi.product_id
ORDER BY total_sales DESC
LIMIT 3;

-- ============================================================================
-- 2.3. Среднее количество заказов на клиента за последние 3 месяца
-- Содержит: ID клиента, среднее количество заказов
-- ============================================================================

CREATE VIEW avg_orders_per_customer_3months AS
SELECT 
    customer_id,
    ROUND(COUNT(order_id) / 3.0, 2) as avg_orders_per_month
FROM orders
WHERE order_date >= DATE_SUB(CURDATE(), INTERVAL 3 MONTH)
GROUP BY customer_id
ORDER BY avg_orders_per_month DESC;

-- ============================================================================
-- ДОПОЛНИТЕЛЬНЫЕ ПОЛЕЗНЫЕ ПРЕДСТАВЛЕНИЯ
-- ============================================================================

-- Детальная информация о продажах (для анализа)
CREATE VIEW detailed_sales AS
SELECT 
    o.order_id,
    o.customer_id,
    o.order_date,
    o.total_amount,
    oi.product_id,
    oi.quantity,
    oi.unit_price,
    (oi.quantity * oi.unit_price) as item_total
FROM orders o
JOIN order_items oi ON o.order_id = oi.order_id;

-- Месячная статистика продаж
CREATE VIEW monthly_sales_summary AS
SELECT 
    YEAR(order_date) as year,
    MONTH(order_date) as month,
    COUNT(DISTINCT order_id) as total_orders,
    COUNT(DISTINCT customer_id) as unique_customers,
    SUM(total_amount) as total_revenue,
    ROUND(AVG(total_amount), 2) as avg_order_value
FROM orders
GROUP BY YEAR(order_date), MONTH(order_date)
ORDER BY year DESC, month DESC;

-- Анализ клиентов (RFM-подобный)
CREATE VIEW customer_analysis AS
SELECT 
    customer_id,
    COUNT(order_id) as total_orders,
    SUM(total_amount) as total_spent,
    ROUND(AVG(total_amount), 2) as avg_order_value,
    MAX(order_date) as last_order_date,
    DATEDIFF(CURDATE(), MAX(order_date)) as days_since_last_order
FROM orders
GROUP BY customer_id
ORDER BY total_spent DESC;