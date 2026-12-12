-- 1. How much merchandise sold? Missing dates stay out of the late rate.
SELECT COUNT(*) AS orders, SUM(goods) AS sales, AVG(goods) AS aov,
       COUNT(DISTINCT buyer) AS buyers, COUNT(late) AS dated,
       SUM(late) AS delayed, AVG(rating) AS rating
FROM selected;

-- 2. How did sales change by purchase month?
SELECT strftime(purchased,'%Y-%m') AS month, SUM(goods) AS sales, COUNT(*) AS orders
FROM selected GROUP BY month ORDER BY month;

-- 3. Which product categories generated the most sales? Use individual line prices.
SELECT category, SUM(price) AS sales, COUNT(*) AS units
FROM selected JOIN lines USING(order_id)
GROUP BY category ORDER BY sales DESC, category;

-- 4. Who purchased again within this period?
WITH customers AS (
    SELECT buyer, COUNT(*) AS orders, SUM(goods) AS spend
    FROM selected GROUP BY buyer
)
SELECT CASE WHEN orders = 1 THEN 'One order' WHEN orders = 2 THEN 'Two orders'
            ELSE 'Three or more' END AS segment,
       COUNT(*) AS buyers, SUM(spend) AS sales
FROM customers GROUP BY segment ORDER BY MIN(orders);

-- 5. Which buyer states generated the most sales?
SELECT region, SUM(goods) AS sales, COUNT(*) AS orders, 100*AVG(late) AS late_pct
FROM selected GROUP BY region ORDER BY sales DESC, region;

-- 6. How did people pay? Attribute split payments to the largest payment part.
SELECT method, COUNT(*) AS orders FROM selected GROUP BY method ORDER BY orders DESC;

-- 7. How do ratings differ between on-time and late deliveries?
SELECT CASE WHEN late = 1 THEN 'Late' ELSE 'On time' END AS delivery,
       COUNT(*) AS orders, COUNT(rating) AS rated, AVG(rating) AS rating,
       100*AVG((rating <= 2)::INT) AS poor_pct
FROM selected WHERE late IS NOT NULL GROUP BY late ORDER BY late;

-- 8. Rank sellers by sales. Count each seller only once per order.
WITH seller_orders AS (
    SELECT order_id, seller_id, seller_state, SUM(price) AS value_brl
    FROM lines GROUP BY order_id, seller_id, seller_state
)
SELECT LEFT(seller_id,8) AS seller, seller_state AS state, COUNT(*) AS orders,
       SUM(value_brl) AS sales, 100*AVG(late) AS late_pct, AVG(rating) AS rating
FROM selected JOIN seller_orders USING(order_id)
GROUP BY seller_id,seller_state ORDER BY sales DESC, seller_id LIMIT 20;

-- 9. Does satisfaction fall further as delays grow?
SELECT CASE WHEN arrived <= promised THEN 'On time' WHEN arrived-promised <= 3 THEN '1-3 days'
            WHEN arrived-promised <= 7 THEN '4-7 days' ELSE '8+ days' END AS delay,
       COUNT(*) AS orders, COUNT(rating) AS rated, AVG(rating) AS rating
FROM selected WHERE late IS NOT NULL GROUP BY delay ORDER BY MIN(arrived-promised);
