-- Zippto Night Owl | Step 3: the 12 business questions
-- Every query writes into one table "answers", which you export to outputs/answers_sql.csv
USE zippto;

DROP TABLE IF EXISTS answers;
CREATE TABLE answers (q INT, metric VARCHAR(50), value DECIMAL(16,4));

-- Q1. Delivered orders after cleaning (16 weeks)
INSERT INTO answers
SELECT 1, 'delivered_orders', COUNT(*) FROM clean_orders;

-- Q2. Net GMV by city since launch
INSERT INTO answers
SELECT 2, CONCAT('net_gmv_', city), SUM(gmv - refund_amount)
FROM clean_orders WHERE since_launch = 1 GROUP BY city;

-- Q3. Night share of orders since launch (%)
INSERT INTO answers
SELECT 3, 'night_share_pct', 100 * AVG(period = 'night')
FROM clean_orders WHERE since_launch = 1;

-- Q4. Average order value since launch
INSERT INTO answers
SELECT 4, CONCAT('aov_', period), AVG(gmv)
FROM clean_orders WHERE since_launch = 1 GROUP BY period;

-- Q5. On-time % since launch
INSERT INTO answers
SELECT 5, CONCAT('on_time_pct_', period), 100 * AVG(on_time)
FROM clean_orders WHERE since_launch = 1 GROUP BY period;

-- Q6. Contribution margin per order since launch.
-- Night store cost = night stores x ALL nights x 2300, so empty store-nights are included.
INSERT INTO answers
WITH nights AS (
  SELECT DATEDIFF(MAX(DATE(created_ist)), '2026-09-28') + 1 AS n FROM clean_orders
),
store_cost AS (
  SELECT (SELECT COUNT(*) FROM stores WHERE TRIM(night_enabled) = 'True')
         * nights.n * c.night_store_cost AS total
  FROM nights CROSS JOIN cost_sheet c
)
SELECT 6, CONCAT('cm_per_order_', o.period),
       (SUM(o.cm_before_store) - IF(o.period = 'night', MAX(s.total), 0)) / COUNT(*)
FROM clean_orders o CROSS JOIN store_cost s
WHERE o.since_launch = 1 GROUP BY o.period;

-- Q7. Night contribution margin per order by city (most negative = the answer)
INSERT INTO answers
WITH nights AS (
  SELECT DATEDIFF(MAX(DATE(created_ist)), '2026-09-28') + 1 AS n FROM clean_orders
),
city_cost AS (
  SELECT s.city, COUNT(*) * MAX(nights.n) * MAX(c.night_store_cost) AS total
  FROM stores s CROSS JOIN nights CROSS JOIN cost_sheet c
  WHERE TRIM(s.night_enabled) = 'True' GROUP BY s.city
)
SELECT 7, CONCAT('night_cm_', o.city), (SUM(o.cm_before_store) - MAX(k.total)) / COUNT(*)
FROM clean_orders o JOIN city_cost k ON k.city = o.city
WHERE o.since_launch = 1 AND o.period = 'night' GROUP BY o.city;

-- Q8. Night repeat rate (%)
INSERT INTO answers
SELECT 8, 'night_repeat_rate_pct', 100 * AVG(n >= 2)
FROM (SELECT customer_id, COUNT(*) AS n FROM clean_orders
      WHERE since_launch = 1 AND period = 'night' GROUP BY customer_id) t;

-- Q9. Refund rate since launch (% of GMV)
INSERT INTO answers
SELECT 9, CONCAT('refund_rate_pct_', period), 100 * SUM(refund_amount) / SUM(gmv)
FROM clean_orders WHERE since_launch = 1 GROUP BY period;

-- Q10. Duplicate rows removed
INSERT INTO answers
SELECT 10, 'duplicate_rows_removed',
       (SELECT COUNT(*) FROM orders_std) - (SELECT COUNT(*) FROM orders_dedup);

-- Q11. Raw rows stamped in UTC
INSERT INTO answers
SELECT 11, 'utc_raw_rows', COUNT(*) FROM raw_orders WHERE created_at LIKE '%Z';

-- Q12. Night orders per ASSIGNED user (users with zero orders stay in the denominator)
INSERT INTO answers
WITH per_group AS (
  SELECT e.experiment_group AS g,
         COUNT(o.order_id) / COUNT(DISTINCT e.customer_id) AS rate
  FROM experiment e
  LEFT JOIN clean_orders o
    ON o.customer_id = e.customer_id AND o.since_launch = 1 AND o.period = 'night'
  GROUP BY e.experiment_group
)
SELECT 12, CONCAT('night_orders_per_user_', g), rate FROM per_group
UNION ALL
SELECT 12, 'lift_pct',
       100 * (MAX(IF(g = 'free_delivery', rate, NULL)) / MAX(IF(g = 'control', rate, NULL)) - 1)
FROM per_group;

-- FINAL: export this result grid as outputs/answers_sql.csv
SELECT q, metric, value FROM answers ORDER BY q, metric;
