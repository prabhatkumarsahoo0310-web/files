# Answer table

Run `sql/01_load.sql` and `sql/02_clean.sql` first; the queries below use the tables they create.

## Q1. Delivered orders after cleaning

**Answer:** 316,981 delivered orders

```sql
INSERT INTO answers
SELECT 1, 'delivered_orders', COUNT(*) FROM clean_orders;
```

## Q2. Net GMV by city since launch

**Answer:** 1. Bengaluru ₹32,123,771.74; 2. Mumbai ₹29,164,027.49; 3. Gurugram ₹17,017,372.66; 4. Hyderabad ₹16,815,852.52

```sql
INSERT INTO answers
SELECT 2, CONCAT('net_gmv_', city), SUM(gmv - refund_amount)
FROM clean_orders WHERE since_launch = 1 GROUP BY city;
```

## Q3. Night share of orders since launch

**Answer:** 16.89%

```sql
INSERT INTO answers
SELECT 3, 'night_share_pct', 100 * AVG(period = 'night')
FROM clean_orders WHERE since_launch = 1;
```

## Q4. Average order value since launch

**Answer:** Night ₹475.08; day ₹575.30

```sql
INSERT INTO answers
SELECT 4, CONCAT('aov_', period), AVG(gmv)
FROM clean_orders WHERE since_launch = 1 GROUP BY period;
```

## Q5. On-time % since launch

**Answer:** Night 80.31%; day 66.58%

```sql
INSERT INTO answers
SELECT 5, CONCAT('on_time_pct_', period), 100 * AVG(on_time)
FROM clean_orders WHERE since_launch = 1 GROUP BY period;
```

## Q6. Contribution margin per order since launch.

**Answer:** Night -₹21.52; day ₹97.17

```sql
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
```

## Q7. Night contribution margin per order by city

**Answer:** Hyderabad (-₹52.14), just below Gurugram (-₹50.65)

```sql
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
```

## Q8. Night repeat rate

**Answer:** 85.72%

```sql
INSERT INTO answers
SELECT 8, 'night_repeat_rate_pct', 100 * AVG(n >= 2)
FROM (SELECT customer_id, COUNT(*) AS n FROM clean_orders
      WHERE since_launch = 1 AND period = 'night' GROUP BY customer_id) t;
```

## Q9. Refund rate since launch

**Answer:** Night 2.72%; day 1.81%

```sql
INSERT INTO answers
SELECT 9, CONCAT('refund_rate_pct_', period), 100 * SUM(refund_amount) / SUM(gmv)
FROM clean_orders WHERE since_launch = 1 GROUP BY period;
```

## Q10. Duplicate rows removed

**Answer:** 3,702

```sql
INSERT INTO answers
SELECT 10, 'duplicate_rows_removed',
       (SELECT COUNT(*) FROM orders_std) - (SELECT COUNT(*) FROM orders_dedup);
```

## Q11. Raw rows stamped in UTC

**Answer:** 102,224

```sql
INSERT INTO answers
SELECT 11, 'utc_raw_rows', COUNT(*) FROM raw_orders WHERE created_at LIKE '%Z';
```

## Q12. Night orders per ASSIGNED user

**Answer:** Free 0.7467; control 0.6501; lift 14.86%

```sql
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
```
