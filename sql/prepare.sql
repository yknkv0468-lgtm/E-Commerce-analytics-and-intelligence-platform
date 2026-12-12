-- A line is one product unit. Preserve its seller and category for sales rankings.
CREATE TABLE lines AS
SELECT i.order_id, i.order_item_id, i.seller_id, s.seller_state,
       COALESCE(t.product_category_name_english, 'other') AS category,
       i.price::DECIMAL(12,2) AS price, i.freight_value, p.product_weight_g
FROM order_items i
JOIN products p USING (product_id)
JOIN sellers s USING (seller_id)
LEFT JOIN product_category_name_translation t USING (product_category_name);

-- Aggregate each child table separately BEFORE joining. Two items and two
-- payments would otherwise produce four rows and double the sales total.
CREATE TABLE sales AS
WITH baskets AS (
    SELECT order_id, SUM(price) AS goods, SUM(freight_value) AS freight,
           SUM(product_weight_g) AS grams,
           COUNT(DISTINCT seller_state) AS origins, MIN(seller_state) AS origin
    FROM lines GROUP BY order_id
), ratings AS (
    SELECT order_id, AVG(review_score) AS rating
    FROM order_reviews GROUP BY order_id
), payments AS (
    SELECT order_id, FIRST(payment_type ORDER BY payment_value DESC, payment_sequential) AS method
    FROM order_payments GROUP BY order_id
)
SELECT o.order_id, c.customer_unique_id AS buyer, c.customer_state AS region,
       order_purchase_timestamp::DATE AS purchased, order_approved_at::DATE AS approved,
       order_estimated_delivery_date::DATE AS promised, order_delivered_customer_date::DATE AS arrived,
       (arrived > promised)::INTEGER AS late, goods, freight, grams,
       origins, origin, rating, COALESCE(method, 'unknown') AS method
FROM orders o JOIN customers c USING(customer_id)
JOIN baskets USING(order_id)
LEFT JOIN ratings USING(order_id)
LEFT JOIN payments USING(order_id)
WHERE order_status = 'delivered';
