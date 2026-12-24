-- Use seven complete prior days so a spike cannot inflate its own baseline.
WITH daily AS (
    SELECT usage_date, COALESCE(SUM(billed_cost), 0) AS spend,
           SUM(CASE WHEN is_retry = 1 THEN billed_cost ELSE 0 END) AS retries
    FROM dim_date LEFT JOIN fact_ai_usage USING (usage_date)
    GROUP BY usage_date
), history AS (
    SELECT daily.*, LAG(spend) OVER (ORDER BY usage_date) AS yesterday,
           AVG(spend) OVER (ORDER BY usage_date ROWS BETWEEN 7 PRECEDING AND 1 PRECEDING) AS baseline,
           ROW_NUMBER() OVER (ORDER BY usage_date) AS day_number
    FROM daily
)
SELECT usage_date, ROUND(CAST(spend AS NUMERIC), 2) AS daily_usd,
       ROUND(CAST(yesterday AS NUMERIC), 2) AS prior_day_usd,
       ROUND(CAST(retries AS NUMERIC), 2) AS retry_usd,
       CASE WHEN day_number > 7 THEN ROUND(CAST(baseline AS NUMERIC), 2) END AS prior_7d_avg_usd,
       CASE WHEN day_number > 7 AND spend > 2 * baseline THEN 1 ELSE 0 END AS anomaly
FROM history ORDER BY usage_date;
