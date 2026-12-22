-- Zippto Night Owl | Step 2: clean the data
USE zippto;

-- 2a. One city spelling, one time zone (IST). legacy_pos is UTC ("...Z"), app is already IST.
DROP TABLE IF EXISTS orders_std;
CREATE TABLE orders_std AS
SELECT order_id, customer_id, store_id,
  CASE LOWER(TRIM(city))
    WHEN 'bombay' THEN 'Mumbai'      WHEN 'mumbai' THEN 'Mumbai'
    WHEN 'bangalore' THEN 'Bengaluru' WHEN 'blr' THEN 'Bengaluru' WHEN 'bengaluru' THEN 'Bengaluru'
    WHEN 'gurgaon' THEN 'Gurugram'   WHEN 'gurugram' THEN 'Gurugram'
    WHEN 'hyd' THEN 'Hyderabad'      WHEN 'hyderabad' THEN 'Hyderabad'
  END AS city,
  IF(created_at LIKE '%Z',
     DATE_ADD(CAST(REPLACE(REPLACE(created_at,'T',' '),'Z','') AS DATETIME), INTERVAL 330 MINUTE),
     CAST(created_at AS DATETIME)) AS created_ist,
  source_system, status,
  CAST(gmv AS DECIMAL(12,2))          AS gmv,
  CAST(discount AS DECIMAL(12,2))     AS discount,
  CAST(delivery_fee AS DECIMAL(12,2)) AS delivery_fee,
  CAST(promised_minutes AS DECIMAL(6,1)) AS promised_minutes,
  CAST(NULLIF(delivered_minutes,'') AS DECIMAL(6,1)) AS delivered_minutes,
  TRIM(is_test) AS is_test
FROM raw_orders;

-- 2b. Remove duplicates: keep one row per order_id (refund rows end in -R, so they stay separate)
DROP TABLE IF EXISTS orders_dedup;
CREATE TABLE orders_dedup AS
SELECT * FROM (
  SELECT s.*, ROW_NUMBER() OVER (PARTITION BY order_id ORDER BY source_system) AS rn
  FROM orders_std s
) x WHERE rn = 1;

-- 2c. Refunds, linked back to the original order
DROP TABLE IF EXISTS refunds;
CREATE TABLE refunds AS
SELECT REPLACE(order_id,'-R','') AS order_id, -SUM(gmv) AS refund_amount
FROM orders_dedup
WHERE status = 'REFUNDED' AND is_test = 'False'
GROUP BY REPLACE(order_id,'-R','');
ALTER TABLE refunds ADD PRIMARY KEY (order_id);

-- 2d. Final table: delivered, non-test orders.
-- Night / since-launch come from the ORDER time, never the refund time.
DROP TABLE IF EXISTS clean_orders;
CREATE TABLE clean_orders AS
SELECT o.order_id, o.customer_id, o.store_id, o.city, o.created_ist,
       IF(HOUR(o.created_ist) < 4, 'night', 'day')           AS period,
       IF(o.created_ist >= '2026-09-28 00:00:00', 1, 0)      AS since_launch,
       o.gmv, o.discount, o.delivery_fee,
       IF(o.delivered_minutes <= o.promised_minutes, 1, 0)   AS on_time,
       COALESCE(r.refund_amount, 0)                          AS refund_amount,
       c.margin * (o.gmv - o.discount) + o.delivery_fee
         - h.rider_cost - c.packaging                        AS cm_before_store
FROM orders_dedup o
CROSS JOIN cost_sheet c
JOIN rider_cost h ON h.hour_ist = HOUR(o.created_ist)
LEFT JOIN refunds r ON r.order_id = o.order_id
WHERE o.status = 'DELIVERED' AND o.is_test = 'False';
ALTER TABLE clean_orders ADD PRIMARY KEY (order_id), ADD INDEX (customer_id);

SELECT COUNT(*) AS clean_delivered_orders FROM clean_orders;
