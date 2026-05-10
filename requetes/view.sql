USE ecommerce_rfm;

CREATE OR REPLACE VIEW vw_customer_order_summary AS
SELECT
  c.id AS customer_id,
  CONCAT(c.first_name, ' ', c.last_name) AS customer_name,
  c.email,
  c.city,
  c.country,
  COUNT(o.id) AS total_orders,
  ROUND(SUM(oi.quantity * oi.unit_price), 2) AS total_spent,
  MAX(o.order_date) AS last_order_date
FROM customers c
LEFT JOIN orders o ON c.id = o.customer_id AND o.status = 'Completed'
LEFT JOIN order_items oi ON o.id = oi.order_id
GROUP BY c.id;
