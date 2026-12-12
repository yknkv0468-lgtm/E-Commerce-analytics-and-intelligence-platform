-- One row per buyer. Use only completed deliveries and reviews known by the snapshot.
WITH history AS (
 SELECT * FROM sales WHERE purchased <= $asof AND arrived <= $asof
), products_per_buyer AS (
 SELECT buyer, count(*) units, count(distinct category) diversity
 FROM history JOIN lines USING(order_id) GROUP BY buyer
), reviews AS (
 SELECT order_id, avg(review_score) rating_then FROM order_reviews
 WHERE review_answer_timestamp::DATE <= $asof GROUP BY order_id
), paid AS (
 SELECT order_id, first(payment_installments ORDER BY payment_value DESC,payment_sequential) installments
 FROM order_payments GROUP BY order_id
), customers AS (
 SELECT buyer, $asof - max(purchased) recency, count(*) frequency,
 sum(goods)::DOUBLE monetary, avg(goods) aov, $asof - min(purchased) tenure,
 sum(freight)/nullif(sum(goods),0) freight_ratio, avg(rating_then) rating,
 avg(late) late_rate, avg(arrived-purchased) delivery_days,
 avg(installments) installments, avg((isodow(purchased)>=6)::INT) weekend,
 max(goods)::DOUBLE max_order
 FROM history LEFT JOIN reviews USING(order_id) LEFT JOIN paid USING(order_id)
 GROUP BY buyer
)
SELECT buyer,recency,frequency,monetary,aov,tenure,units/frequency basket,
 diversity,freight_ratio,rating,late_rate,delivery_days,installments,
 monetary/units unit_price,weekend,max_order
FROM customers JOIN products_per_buyer USING(buyer) ORDER BY buyer
