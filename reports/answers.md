# Zippto Night Owl - validated answer table

**Basis:** Delivered orders, one per order ID, after excluding tests; all hours in IST. Since launch = 28 Sep 2026 00:00 IST. Monetary amounts INR.

| # | Business question | Answer from SQLite | Exact query |
|---|---|---|---|
| 1 | Delivered orders after cleaning, all sixteen weeks | clean_delivered_orders=316,981 | `SELECT COUNT(*) AS clean_delivered_orders FROM clean_orders;` |
| 2 | Net GMV by city since launch, ranked in INR | city=Bengaluru, net_gmv_inr=32123771.74, city_rank=1 \| city=Mumbai, net_gmv_inr=29164027.49, city_rank=2 \| city=Gurugram, net_gmv_inr=17017372.66, city_rank=3 \| city=Hyderabad, net_gmv_inr=16815852.52, city_rank=4 | `SELECT city_clean AS city,        ROUND(SUM(gmv - refund_gmv),2) AS net_gmv_inr,        DENSE_RANK() OVER (ORDER BY SUM(gmv - refund_gmv) DESC) AS city_rank FROM clean_orders WHERE post_launch = 1 GROUP BY city_clean ORDER BY net_gmv_inr DESC;` |
| 3 | Night order share of all delivered orders since launch | night_orders=29,343, total_orders=173,726, night_share_pct=16.8904 | `SELECT SUM(is_night) AS night_orders,        COUNT(*) AS total_orders,        ROUND(100.0 * SUM(is_night) / COUNT(*),4) AS night_share_pct FROM clean_orders WHERE post_launch = 1;` |
| 4 | Gross merchandise value average per delivered order (before refunds) | period=night, orders=29,343, aov_gmv_inr=475.08 \| period=day, orders=144,383, aov_gmv_inr=575.3 | `SELECT CASE is_night WHEN 1 THEN 'night' ELSE 'day' END AS period,        COUNT(*) AS orders,        ROUND(AVG(gmv),2) AS aov_gmv_inr FROM clean_orders WHERE post_launch = 1 GROUP BY is_night ORDER BY is_night DESC;` |
| 5 | On time means actual minutes <= promised minutes | period=night, on_time_orders=23,566, orders=29,343, on_time_pct=80.31 \| period=day, on_time_orders=96,136, orders=144,383, on_time_pct=66.58 | `SELECT CASE is_night WHEN 1 THEN 'night' ELSE 'day' END AS period,        SUM(on_time) AS on_time_orders,        COUNT(*) AS orders,        ROUND(100.0 * SUM(on_time)/COUNT(*),2) AS on_time_pct FROM clean_orders WHERE post_launch = 1 GROUP BY is_night ORDER BY is_night DESC;` |
| 6 | Margin per order. Store cost allocated from complete store-night calendar | period=night, orders=29,343, net_revenue_inr=3253201.95, rider_cost_inr=1701894.0, packaging_cost_inr=205401.0, store_cost_inr=2060800.0, total_cm_inr=-714893.05, cm_per_order_inr=-24.36 \| period=day, orders=144,383, net_revenue_inr=19736432.55, rider_cost_inr=5026270.0, packaging_cost_inr=1010681.0, store_cost_inr=0.0, total_cm_inr=13699481.55, cm_per_order_inr=94.88 | `SELECT CASE is_night WHEN 1 THEN 'night' ELSE 'day' END AS period,        COUNT(*) AS orders,        ROUND(SUM(net_revenue),2) AS net_revenue_inr,        ROUND(SUM(rider_cost),2) AS rider_cost_inr,        ROUND(SUM(packaging_cost),2) AS packaging_cost_inr,        ROUND(SUM(night_store_cost),2) AS store_cost_inr,        ROUND(SUM(net_revenue - rider_cost - packaging_cost - night_store_cost),2) AS total_cm_inr,        ROUND(SUM(net_revenue - rider_cost - packaging_cost - night_store_cost)/COUNT(*),2) AS cm_per_order_inr FROM clean_orders WHERE post_launch = 1 GROUP BY is_night ORDER BY is_night DESC;` |
| 7 | Most negative (lowest) night contribution margin per order | city=Hyderabad, night_orders=5,061, total_cm_inr=-276700.42, night_cm_per_order_inr=-54.67 | `SELECT city_clean AS city,        COUNT(*) AS night_orders,        ROUND(SUM(contribution_margin),2) AS total_cm_inr,        ROUND(AVG(contribution_margin),2) AS night_cm_per_order_inr FROM clean_orders WHERE post_launch = 1 AND is_night = 1 GROUP BY city_clean ORDER BY night_cm_per_order_inr ASC LIMIT 1;` |
| 8 | Night repeat share of customers placing at least one night order | night_customers=8,968, repeat_night_customers=7,687, repeat_rate_pct=85.72 | `WITH night_by_customer AS (   SELECT customer_id, COUNT(*) AS n   FROM clean_orders WHERE post_launch = 1 AND is_night = 1   GROUP BY customer_id ) SELECT COUNT(*) AS night_customers,        SUM(CASE WHEN n >= 2 THEN 1 ELSE 0 END) AS repeat_night_customers,        ROUND(100.0*SUM(CASE WHEN n >= 2 THEN 1 ELSE 0 END)/COUNT(*),2) AS repeat_rate_pct FROM night_by_customer;` |
| 9 | Refund amount divided by gross original GMV, by placement window | period=night, refunded_gmv_inr=378998.28, gross_gmv_inr=13940154.26, refund_rate_pct=2.72 \| period=day, refunded_gmv_inr=1503782.75, gross_gmv_inr=83063651.18, refund_rate_pct=1.81 | `SELECT CASE is_night WHEN 1 THEN 'night' ELSE 'day' END AS period,        ROUND(SUM(refund_gmv),2) AS refunded_gmv_inr,        ROUND(SUM(gmv),2) AS gross_gmv_inr,        ROUND(100.0 * SUM(refund_gmv)/SUM(gmv),2) AS refund_rate_pct FROM clean_orders WHERE post_launch = 1 GROUP BY is_night ORDER BY is_night DESC;` |
| 10 | Number of duplicate order IDs removed before test exclusion | duplicate_rows_removed=3,702 | `SELECT CAST(value AS INTEGER) AS duplicate_rows_removed FROM quality_audit WHERE metric = 'duplicate_rows_removed';` |
| 11 | UTC-stamped rows counted in ORIGINAL (pre-cleaning) raw data | utc_stamped_raw_rows=102,224 | `SELECT CAST(value AS INTEGER) AS utc_stamped_raw_rows FROM quality_audit WHERE metric = 'raw_utc_rows';` |
| 12 | Intent-to-treat night orders / ALL assigned users, including zero buyers | free_assigned_users=21,098, free_night_orders=15,754, free_orders_per_user=0.746706, control_assigned_users=20,902, control_night_orders=13,589, control_orders_per_user=0.650129, lift_pct=14.85 | `WITH grp AS (   SELECT e.experiment_group AS grp,          COUNT(DISTINCT e.customer_id) AS users,          COUNT(o.order_id) AS orders,          1.0*COUNT(o.order_id)/COUNT(DISTINCT e.customer_id) AS orders_per_user   FROM experiment_assignment e   LEFT JOIN clean_orders o     ON e.customer_id = o.customer_id    AND o.post_launch = 1 AND o.is_night = 1   GROUP BY e.experiment_group ) SELECT t.users AS free_assigned_users, t.orders AS free_night_orders,        ROUND(t.orders_per_user,6) AS free_orders_per_user,        c.users AS control_assigned_users, c.orders AS control_night_orders,        ROUND(c.orders_per_user,6) AS control_orders_per_user,        ROUND(100.0*(t.orders_per_user/c.orders_per_user-1),2) AS lift_pct FROM grp t JOIN grp c   ON t.grp = 'free_delivery' AND c.grp = 'control';` |

## Executable queries (readable, unminified)

These are the exact statements run against `data/processed/zippto.sqlite`.

### Q1 - Delivered orders after cleaning, all sixteen weeks

```sql
SELECT COUNT(*) AS clean_delivered_orders
FROM clean_orders;
```

### Q2 - Net GMV by city since launch, ranked in INR

```sql
SELECT city_clean AS city,
       ROUND(SUM(gmv - refund_gmv),2) AS net_gmv_inr,
       DENSE_RANK() OVER (ORDER BY SUM(gmv - refund_gmv) DESC) AS city_rank
FROM clean_orders
WHERE post_launch = 1
GROUP BY city_clean
ORDER BY net_gmv_inr DESC;
```

### Q3 - Night order share of all delivered orders since launch

```sql
SELECT SUM(is_night) AS night_orders,
       COUNT(*) AS total_orders,
       ROUND(100.0 * SUM(is_night) / COUNT(*),4) AS night_share_pct
FROM clean_orders WHERE post_launch = 1;
```

### Q4 - Gross merchandise value average per delivered order (before refunds)

```sql
SELECT CASE is_night WHEN 1 THEN 'night' ELSE 'day' END AS period,
       COUNT(*) AS orders,
       ROUND(AVG(gmv),2) AS aov_gmv_inr
FROM clean_orders WHERE post_launch = 1
GROUP BY is_night ORDER BY is_night DESC;
```

### Q5 - On time means actual minutes <= promised minutes

```sql
SELECT CASE is_night WHEN 1 THEN 'night' ELSE 'day' END AS period,
       SUM(on_time) AS on_time_orders,
       COUNT(*) AS orders,
       ROUND(100.0 * SUM(on_time)/COUNT(*),2) AS on_time_pct
FROM clean_orders WHERE post_launch = 1
GROUP BY is_night ORDER BY is_night DESC;
```

### Q6 - Margin per order. Store cost allocated from complete store-night calendar

```sql
SELECT CASE is_night WHEN 1 THEN 'night' ELSE 'day' END AS period,
       COUNT(*) AS orders,
       ROUND(SUM(net_revenue),2) AS net_revenue_inr,
       ROUND(SUM(rider_cost),2) AS rider_cost_inr,
       ROUND(SUM(packaging_cost),2) AS packaging_cost_inr,
       ROUND(SUM(night_store_cost),2) AS store_cost_inr,
       ROUND(SUM(net_revenue - rider_cost - packaging_cost - night_store_cost),2) AS total_cm_inr,
       ROUND(SUM(net_revenue - rider_cost - packaging_cost - night_store_cost)/COUNT(*),2) AS cm_per_order_inr
FROM clean_orders WHERE post_launch = 1
GROUP BY is_night ORDER BY is_night DESC;
```

### Q7 - Most negative (lowest) night contribution margin per order

```sql
SELECT city_clean AS city,
       COUNT(*) AS night_orders,
       ROUND(SUM(contribution_margin),2) AS total_cm_inr,
       ROUND(AVG(contribution_margin),2) AS night_cm_per_order_inr
FROM clean_orders
WHERE post_launch = 1 AND is_night = 1
GROUP BY city_clean
ORDER BY night_cm_per_order_inr ASC LIMIT 1;
```

### Q8 - Night repeat share of customers placing at least one night order

```sql
WITH night_by_customer AS (
  SELECT customer_id, COUNT(*) AS n
  FROM clean_orders WHERE post_launch = 1 AND is_night = 1
  GROUP BY customer_id
)
SELECT COUNT(*) AS night_customers,
       SUM(CASE WHEN n >= 2 THEN 1 ELSE 0 END) AS repeat_night_customers,
       ROUND(100.0*SUM(CASE WHEN n >= 2 THEN 1 ELSE 0 END)/COUNT(*),2) AS repeat_rate_pct
FROM night_by_customer;
```

### Q9 - Refund amount divided by gross original GMV, by placement window

```sql
SELECT CASE is_night WHEN 1 THEN 'night' ELSE 'day' END AS period,
       ROUND(SUM(refund_gmv),2) AS refunded_gmv_inr,
       ROUND(SUM(gmv),2) AS gross_gmv_inr,
       ROUND(100.0 * SUM(refund_gmv)/SUM(gmv),2) AS refund_rate_pct
FROM clean_orders WHERE post_launch = 1
GROUP BY is_night ORDER BY is_night DESC;
```

### Q10 - Number of duplicate order IDs removed before test exclusion

```sql
SELECT CAST(value AS INTEGER) AS duplicate_rows_removed
FROM quality_audit WHERE metric = 'duplicate_rows_removed';
```

### Q11 - UTC-stamped rows counted in ORIGINAL (pre-cleaning) raw data

```sql
SELECT CAST(value AS INTEGER) AS utc_stamped_raw_rows
FROM quality_audit WHERE metric = 'raw_utc_rows';
```

### Q12 - Intent-to-treat night orders / ALL assigned users, including zero buyers

```sql
WITH grp AS (
  SELECT e.experiment_group AS grp,
         COUNT(DISTINCT e.customer_id) AS users,
         COUNT(o.order_id) AS orders,
         1.0*COUNT(o.order_id)/COUNT(DISTINCT e.customer_id) AS orders_per_user
  FROM experiment_assignment e
  LEFT JOIN clean_orders o
    ON e.customer_id = o.customer_id
   AND o.post_launch = 1 AND o.is_night = 1
  GROUP BY e.experiment_group
)
SELECT t.users AS free_assigned_users, t.orders AS free_night_orders,
       ROUND(t.orders_per_user,6) AS free_orders_per_user,
       c.users AS control_assigned_users, c.orders AS control_night_orders,
       ROUND(c.orders_per_user,6) AS control_orders_per_user,
       ROUND(100.0*(t.orders_per_user/c.orders_per_user-1),2) AS lift_pct
FROM grp t JOIN grp c
  ON t.grp = 'free_delivery' AND c.grp = 'control';
```
