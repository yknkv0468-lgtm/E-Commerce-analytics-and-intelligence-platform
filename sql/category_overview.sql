-- A mixed basket contributes only its matching items to each category.
WITH items AS (
    SELECT order_id, category, SUM(price) AS amount
    FROM lines GROUP BY order_id, category
), purchases AS (
    SELECT category, strftime(purchased, '%Y-%m') AS month,
           region, amount, late, rating
    FROM selected JOIN items USING (order_id)
)
SELECT category, month, region, SUM(amount) AS sales, COUNT(*) AS orders,
       COUNT(late) AS dated, COUNT(*) FILTER (late = 1) AS delayed,
       AVG(rating) FILTER (late = 0) AS on_rating,
       AVG(rating) FILTER (late = 1) AS late_rating
FROM purchases
GROUP BY GROUPING SETS ((category), (category, month), (category, region))
ORDER BY category, sales DESC, region, month;
