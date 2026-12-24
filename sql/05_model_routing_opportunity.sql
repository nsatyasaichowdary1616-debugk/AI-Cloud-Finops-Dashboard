-- Scenario: lift research reads to 50% and route all eligible simple calls.
-- Research is complex, so the two savings pools are disjoint. Hold volume fixed.
WITH scenario AS (
    SELECT 0.50 AS target_hit, 1.0 AS routed_share
), priced AS (
    SELECT f.*, d.complexity_tier, p.input_usd_per_million - p.read_usd_per_million AS discount,
           CASE WHEN f.token_direction = 'Output' THEN s.output_usd_per_million
                WHEN f.token_cache_action = 'Read' THEN s.read_usd_per_million
                WHEN f.token_cache_action = 'Write' THEN s.write_usd_per_million
                ELSE s.input_usd_per_million END AS small_rate
    FROM fact_ai_usage f
    JOIN dim_feature d USING (feature_id)
    JOIN dim_model_pricing p USING (pricing_id)
    JOIN dim_model_pricing s ON s.model_family = 'small'
        AND f.usage_date BETWEEN s.effective_start_date AND s.effective_end_date
), pools AS (
    SELECT SUM(billed_cost) AS spend, COUNT(*) AS priced_lines,
           SUM(CASE WHEN complexity_tier = 'simple' AND model_family IN ('frontier', 'mid')
                    THEN billed_cost - consumed_tokens * small_rate / 1000000.0 ELSE 0 END) AS routing,
           SUM(CASE WHEN feature_id = 'research' AND token_direction = 'Input'
                    THEN consumed_tokens ELSE 0 END) AS inputs,
           SUM(CASE WHEN feature_id = 'research' AND token_direction = 'Input'
                    AND token_cache_action = 'Read' THEN consumed_tokens ELSE 0 END) AS hits,
           SUM(CASE WHEN feature_id = 'research' AND token_direction = 'Input'
                    AND token_cache_action = 'Uncached' THEN consumed_tokens ELSE 0 END) AS eligible,
           SUM(CASE WHEN feature_id = 'research' AND token_direction = 'Input'
                    AND token_cache_action = 'Uncached'
                    THEN consumed_tokens * discount / 1000000.0 ELSE 0 END) AS cache_pool
    FROM priced
), savings AS (
    -- Convert only the needed share of uncached input, preserving all writes.
    SELECT priced_lines, spend, target_hit, routed_share, routed_share * routing AS route_gain,
           CASE WHEN eligible = 0 OR hits >= target_hit * inputs THEN 0
                WHEN target_hit * inputs - hits >= eligible THEN cache_pool
                ELSE cache_pool * (target_hit * inputs - hits) / eligible END AS cache_gain
    FROM pools CROSS JOIN scenario
)
SELECT priced_lines, 100 * target_hit AS target_hit_pct, 100 * routed_share AS routed_pct,
       ROUND(CAST(spend AS NUMERIC), 2) AS current_usd,
       ROUND(CAST(cache_gain AS NUMERIC), 2) AS cache_savings_usd,
       ROUND(CAST(route_gain AS NUMERIC), 2) AS routing_savings_usd,
       ROUND(CAST(cache_gain + route_gain AS NUMERIC), 2) AS total_savings_usd,
       ROUND(CAST(spend - cache_gain - route_gain AS NUMERIC), 2) AS projected_usd
FROM savings;
