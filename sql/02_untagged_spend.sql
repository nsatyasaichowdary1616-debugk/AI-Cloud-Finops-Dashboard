-- A credential can rotate. Use it for investigation without inferring an owner.
WITH shadow AS (
    SELECT month, credential_id, COUNT(*) AS billing_lines, SUM(billed_cost) AS spend
    FROM fact_ai_usage JOIN dim_date USING (usage_date)
    WHERE principal_id IS NULL
    GROUP BY month, credential_id
)
SELECT month, credential_id, billing_lines,
       ROUND(CAST(spend AS NUMERIC), 2) AS untagged_usd,
       DENSE_RANK() OVER (PARTITION BY month ORDER BY spend DESC) AS spend_rank
FROM shadow
ORDER BY month, spend_rank, credential_id;
