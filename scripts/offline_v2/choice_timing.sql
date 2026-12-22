-- 122. Run in DuckDB from the repository root on pinned experiment 120.
-- Each market is independent. A scope may first appear after other scopes.
WITH quotes AS (
  SELECT *,
    observed = min(observed) OVER (PARTITION BY stat, period, match_key, scope) AS first_scope,
    decision = min(decision) OVER (PARTITION BY stat, period, match_key) AS first_decision,
    observed > min(observed) OVER (PARTITION BY stat, period, offer) AS repeated_offer
  FROM read_parquet('data/v2/research_120/*_predictions.parquet')
), losses AS (
  SELECT stat, period, first_scope, match_key, count(*) AS graded,
         avg((candidate-y)^2 - (price-y)^2) AS delta
  FROM quotes
  WHERE y IS NOT NULL
  GROUP BY ALL
), calibration AS (
  SELECT stat, period, first_scope, sum(graded) AS graded_prices, avg(delta) AS brier_delta
  FROM losses GROUP BY ALL
), picks AS (
  SELECT q.stat, q.period, q.first_scope,
         count(*) AS choices, count(*) - count(q.y) AS unknown,
         count(*) FILTER(q.first_decision) AS earliest,
         count(*) FILTER(q.repeated_offer) AS repeat,
         count(*) FILTER(q.y = (p.side='over')::int) AS wins,
         sum(p.taken * (q.y = (p.side='over')::int)::int - 1) AS profit,
         count(p.clv) AS closes, count(p.clv) FILTER(q.y IS NOT NULL) AS graded_closes
  FROM quotes q
  JOIN read_parquet('data/v2/research_120/*_priced.parquet') p
    USING(stat, period, match_key, key)
  GROUP BY ALL
)
SELECT *
FROM calibration FULL JOIN picks USING(stat, period, first_scope)
ORDER BY stat, period, first_scope DESC;
