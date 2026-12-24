-- Each subscriber pays once per calendar month, including months without usage.
WITH cost AS (
    SELECT principal_id, month, SUM(billed_cost) AS spend
    FROM fact_ai_usage JOIN dim_date USING (usage_date)
    WHERE principal_id IS NOT NULL
    GROUP BY principal_id, month
), monthly AS (
    SELECT c.principal_id, c.segment, m.month,
           c.monthly_subscription_usd AS revenue_usd, COALESCE(cost.spend, 0) AS spend
    FROM dim_customer c CROSS JOIN (SELECT DISTINCT month FROM dim_date) m
    LEFT JOIN cost ON cost.principal_id = c.principal_id AND cost.month = m.month
)
SELECT principal_id, segment, month, revenue_usd,
       ROUND(CAST(spend AS NUMERIC), 2) AS ai_cost_usd,
       ROUND(CAST(100.0 * (revenue_usd - spend) / NULLIF(revenue_usd, 0) AS NUMERIC), 2) AS gross_margin_pct,
       CASE WHEN spend > revenue_usd THEN 1 ELSE 0 END AS negative_margin,
       DENSE_RANK() OVER (PARTITION BY month ORDER BY spend - revenue_usd DESC) AS loss_rank
FROM monthly
ORDER BY month, loss_rank, principal_id;
