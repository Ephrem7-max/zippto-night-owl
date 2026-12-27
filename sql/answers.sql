-- Q1: Delivered orders after cleaning, all sixteen weeks
SELECT COUNT(*) AS clean_delivered_orders
FROM clean_orders;

-- Q2: Net GMV by city since launch, ranked in INR
SELECT city_clean AS city,
       ROUND(SUM(gmv - refund_gmv),2) AS net_gmv_inr,
       DENSE_RANK() OVER (ORDER BY SUM(gmv - refund_gmv) DESC) AS city_rank
FROM clean_orders
WHERE post_launch = 1
GROUP BY city_clean
ORDER BY net_gmv_inr DESC;

-- Q3: Night order share of all delivered orders since launch
SELECT SUM(is_night) AS night_orders,
       COUNT(*) AS total_orders,
       ROUND(100.0 * SUM(is_night) / COUNT(*),4) AS night_share_pct
FROM clean_orders WHERE post_launch = 1;

-- Q4: Gross merchandise value average per delivered order (before refunds)
SELECT CASE is_night WHEN 1 THEN 'night' ELSE 'day' END AS period,
       COUNT(*) AS orders,
       ROUND(AVG(gmv),2) AS aov_gmv_inr
FROM clean_orders WHERE post_launch = 1
GROUP BY is_night ORDER BY is_night DESC;

-- Q5: On time means actual minutes <= promised minutes
SELECT CASE is_night WHEN 1 THEN 'night' ELSE 'day' END AS period,
       SUM(on_time) AS on_time_orders,
       COUNT(*) AS orders,
       ROUND(100.0 * SUM(on_time)/COUNT(*),2) AS on_time_pct
FROM clean_orders WHERE post_launch = 1
GROUP BY is_night ORDER BY is_night DESC;

-- Q6: Margin per order. Store cost allocated from complete store-night calendar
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

-- Q7: Most negative (lowest) night contribution margin per order
SELECT city_clean AS city,
       COUNT(*) AS night_orders,
       ROUND(SUM(contribution_margin),2) AS total_cm_inr,
       ROUND(AVG(contribution_margin),2) AS night_cm_per_order_inr
FROM clean_orders
WHERE post_launch = 1 AND is_night = 1
GROUP BY city_clean
ORDER BY night_cm_per_order_inr ASC LIMIT 1;

-- Q8: Night repeat share of customers placing at least one night order
WITH night_by_customer AS (
  SELECT customer_id, COUNT(*) AS n
  FROM clean_orders WHERE post_launch = 1 AND is_night = 1
  GROUP BY customer_id
)
SELECT COUNT(*) AS night_customers,
       SUM(CASE WHEN n >= 2 THEN 1 ELSE 0 END) AS repeat_night_customers,
       ROUND(100.0*SUM(CASE WHEN n >= 2 THEN 1 ELSE 0 END)/COUNT(*),2) AS repeat_rate_pct
FROM night_by_customer;

-- Q9: Refund amount divided by gross original GMV, by placement window
SELECT CASE is_night WHEN 1 THEN 'night' ELSE 'day' END AS period,
       ROUND(SUM(refund_gmv),2) AS refunded_gmv_inr,
       ROUND(SUM(gmv),2) AS gross_gmv_inr,
       ROUND(100.0 * SUM(refund_gmv)/SUM(gmv),2) AS refund_rate_pct
FROM clean_orders WHERE post_launch = 1
GROUP BY is_night ORDER BY is_night DESC;

-- Q10: Number of duplicate order IDs removed before test exclusion
SELECT CAST(value AS INTEGER) AS duplicate_rows_removed
FROM quality_audit WHERE metric = 'duplicate_rows_removed';

-- Q11: UTC-stamped rows counted in ORIGINAL (pre-cleaning) raw data
SELECT CAST(value AS INTEGER) AS utc_stamped_raw_rows
FROM quality_audit WHERE metric = 'raw_utc_rows';

-- Q12: Intent-to-treat night orders / ALL assigned users, including zero buyers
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
