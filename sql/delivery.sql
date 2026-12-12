-- Median coordinates protect against noisy ZIP entries. Collapse before joining.
WITH geo AS (
 SELECT geolocation_zip_code_prefix::INT AS zip, median(geolocation_lat) AS lat,
        median(geolocation_lng) AS lon
 FROM geolocation WHERE geolocation_lat BETWEEN -34 AND 6 AND geolocation_lng BETWEEN -74 AND -32
 GROUP BY zip
), basket AS (
 SELECT order_id, count(*) AS items,
        sum(product_length_cm * product_height_cm * product_width_cm) AS volume,
        first(seller_id ORDER BY l.price DESC, order_item_id) AS seller_id,
        first(category ORDER BY l.price DESC, order_item_id) AS category
 FROM lines l JOIN order_items USING(order_id,order_item_id,seller_id)
 JOIN products USING(product_id) GROUP BY order_id
), base AS (
 SELECT s.order_id, s.approved, s.arrived, s.late, s.origin, s.region,
        s.promised-s.approved AS days, s.grams/1000 AS kg, s.freight/s.goods AS ratio,
        s.goods::DOUBLE AS goods, b.seller_id, b.items, b.category, b.volume::DOUBLE AS volume,
        s.origin=s.region AS same_state, month(s.purchased) AS purchase_month,
        isodow(s.purchased) AS weekday,
        12742*asin(sqrt(pow(sin(radians(a.lat-z.lat)/2),2)
        +cos(radians(a.lat))*cos(radians(z.lat))*pow(sin(radians(a.lon-z.lon)/2),2))) AS km
 FROM sales s JOIN basket b USING(order_id)
 JOIN orders USING(order_id) JOIN customers USING(customer_id) JOIN sellers USING(seller_id)
 LEFT JOIN geo a ON a.zip=seller_zip_code_prefix::INT
 LEFT JOIN geo z ON z.zip=customer_zip_code_prefix::INT
 WHERE origins=1 AND approved IS NOT NULL AND late IS NOT NULL
 AND grams IS NOT NULL AND goods>0 AND promised>=approved
), events AS (
 -- Each order creates one query at approval and one observation at arrival.
 SELECT order_id,seller_id,origin,region,approved AS dt,NULL::INT AS outcome FROM base
 UNION ALL
 SELECT order_id,seller_id,origin,region,arrived,late FROM base WHERE arrived>=approved
), history AS (
 SELECT order_id,outcome,
   (coalesce(sum(outcome) OVER sellers_hist,0)+1)/(count(outcome) OVER sellers_hist+20) AS seller_rate,
   (coalesce(sum(outcome) OVER route_hist,0)+1)/(count(outcome) OVER route_hist+20) AS route_rate
 FROM events
 WINDOW sellers_hist AS (PARTITION BY seller_id ORDER BY dt RANGE BETWEEN INTERVAL 60 DAY PRECEDING AND INTERVAL 1 DAY PRECEDING),
 route_hist AS (PARTITION BY origin,region ORDER BY dt RANGE BETWEEN INTERVAL 60 DAY PRECEDING AND INTERVAL 1 DAY PRECEDING)
)
SELECT base.*,seller_rate,route_rate FROM base JOIN history USING(order_id)
WHERE outcome IS NULL ORDER BY approved,order_id
