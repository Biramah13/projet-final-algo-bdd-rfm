USE ecommerce_rfm;

WITH order_totals AS (
  SELECT
    o.id AS order_id,
    o.customer_id,
    o.order_date,
    SUM(oi.quantity * oi.unit_price) AS order_value
  FROM orders o
  JOIN order_items oi ON o.id = oi.order_id
  WHERE o.status = 'Completed'
  GROUP BY o.id, o.customer_id, o.order_date
),
rfm_base AS (
  SELECT
    c.id AS customer_id,
    CONCAT(c.first_name, ' ', c.last_name) AS customer_name,
    MAX(ot.order_date) AS last_order_date,
    DATEDIFF('2025-01-01', MAX(ot.order_date)) AS recency,
    COUNT(ot.order_id) AS frequency,
    ROUND(SUM(ot.order_value), 2) AS monetary
  FROM order_totals ot
  JOIN customers c ON c.id = ot.customer_id
  GROUP BY c.id, c.first_name, c.last_name
)
SELECT
  customer_id,
  customer_name,
  last_order_date,
  recency,
  frequency,
  monetary,
  CASE
    WHEN recency <= 30 AND frequency >= 4 AND monetary >= 800 THEN 'Champions'
    WHEN frequency >= 3 AND monetary >= 400 THEN 'Clients fideles'
    WHEN recency <= 90 AND frequency >= 2 THEN 'Clients a potentiel'
    WHEN recency BETWEEN 91 AND 180 THEN 'Clients a risque'
    ELSE 'Clients perdus'
  END AS segment
FROM rfm_base
ORDER BY monetary DESC;
