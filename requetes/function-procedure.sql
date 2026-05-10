USE ecommerce_rfm;

DELIMITER $$
CREATE FUNCTION calculate_order_total(order_id INT)
RETURNS DECIMAL(10,2)
DETERMINISTIC
BEGIN
  RETURN COALESCE(
    (SELECT SUM(quantity * unit_price)
     FROM order_items
     WHERE order_items.order_id = order_id),
    0.00
  );
END$$
DELIMITER ;
