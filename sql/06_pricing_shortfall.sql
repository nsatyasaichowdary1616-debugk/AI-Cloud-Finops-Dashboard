-- Match the Power BI period measure. Net each subscriber across months
-- before summing deficits. Profitable customers cannot offset other losses.
WITH period AS (
    SELECT COUNT(DISTINCT month) AS months FROM dim_date
), accounts AS (
    SELECT c.principal_id, c.segment,
           c.monthly_subscription_usd * p.months AS revenue,
           COALESCE(SUM(f.billed_cost), 0) AS cost
    FROM dim_customer c CROSS JOIN period p
    LEFT JOIN fact_ai_usage f ON f.principal_id = c.principal_id
    GROUP BY c.principal_id, c.segment, c.monthly_subscription_usd, p.months
)
SELECT segment, COUNT(*) AS loss_accounts,
       ROUND(CAST(SUM(revenue) AS NUMERIC), 2) AS revenue_usd,
       ROUND(CAST(SUM(cost) AS NUMERIC), 2) AS attributed_cost_usd,
       ROUND(CAST(SUM(cost - revenue) AS NUMERIC), 2) AS shortfall_usd
FROM accounts
WHERE cost > revenue
GROUP BY segment
ORDER BY shortfall_usd DESC;
