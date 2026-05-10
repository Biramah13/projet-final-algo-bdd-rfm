USE ecommerce_rfm;

-- 1) Top 10 clients par montant dépensé
SELECT
  c.id AS customer_id,
  CONCAT(c.first_name, ' ', c.last_name) AS customer_name,
  SUM(oi.quantity * oi.unit_price) AS total_spent
FROM customers c
JOIN orders o ON c.id = o.customer_id
JOIN order_items oi ON o.id = oi.order_id
WHERE o.status = 'Completed'
GROUP BY c.id
ORDER BY total_spent DESC
LIMIT 10;

-- 2) Produits de la catégorie Electronics à plus de 100 €
SELECT *
FROM products
WHERE category = 'Electronics'
  AND price > 100
ORDER BY price DESC;

-- 3) Chiffre d'affaires mensuel en 2024
SELECT
  DATE_FORMAT(o.order_date, '%Y-%m') AS month,
  SUM(oi.quantity * oi.unit_price) AS revenue
FROM orders o
JOIN order_items oi ON o.id = oi.order_id
WHERE o.status = 'Completed'
  AND YEAR(o.order_date) = 2024
GROUP BY month
HAVING revenue > 200
ORDER BY month;

-- 4) Clients avec plus de 3 commandes
SELECT
  c.id,
  CONCAT(c.first_name, ' ', c.last_name) AS customer_name,
  COUNT(o.id) AS orders_count
FROM customers c
JOIN orders o ON c.id = o.customer_id
WHERE o.status = 'Completed'
GROUP BY c.id
HAVING orders_count > 3
ORDER BY orders_count DESC;

-- 5) Commandes dont le montant est supérieur à la moyenne
WITH order_totals AS (
  SELECT
    o.id,
    SUM(oi.quantity * oi.unit_price) AS total_value
  FROM orders o
  JOIN order_items oi ON o.id = oi.order_id
  WHERE o.status = 'Completed'
  GROUP BY o.id
)
SELECT o.id, o.order_date, o.shipping_city, ot.total_value
FROM orders o
JOIN order_totals ot ON o.id = ot.id
WHERE ot.total_value > (
  SELECT AVG(total_value) FROM order_totals
)
ORDER BY ot.total_value DESC
LIMIT 10;
