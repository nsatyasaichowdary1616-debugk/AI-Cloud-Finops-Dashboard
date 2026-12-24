-- Synthetic retry lines represent extra attempts. Count input cache buckets once.
WITH usage_totals AS (
    SELECT feature_id, SUM(billed_cost) AS spend,
           SUM(CASE WHEN is_retry = 1 THEN billed_cost ELSE 0 END) AS retries,
           SUM(CASE WHEN token_direction = 'Output' THEN consumed_tokens ELSE 0 END) AS output_tokens,
           SUM(CASE WHEN token_direction = 'Input' THEN consumed_tokens ELSE 0 END) AS input_tokens,
           SUM(CASE WHEN token_direction = 'Input' AND token_cache_action = 'Read'
                    THEN consumed_tokens ELSE 0 END) AS read_tokens,
           SUM(CASE WHEN token_direction = 'Input' AND token_cache_action = 'Write'
                    THEN consumed_tokens ELSE 0 END) AS write_tokens,
           SUM(CASE WHEN token_direction = 'Input' AND token_cache_action = 'Uncached'
                    THEN consumed_tokens ELSE 0 END) AS uncached_tokens
    FROM fact_ai_usage GROUP BY feature_id
)
SELECT feature_id, input_tokens, read_tokens, write_tokens, uncached_tokens, output_tokens,
       ROUND(100.0 * read_tokens / NULLIF(input_tokens, 0), 2) AS cache_hit_pct,
       ROUND(1.0 * input_tokens / NULLIF(output_tokens, 0), 2) AS input_output_ratio,
       ROUND(CAST(spend AS NUMERIC), 2) AS spend_usd,
       ROUND(CAST(retries AS NUMERIC), 2) AS retry_waste_usd
FROM usage_totals ORDER BY spend DESC;
