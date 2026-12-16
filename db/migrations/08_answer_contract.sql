-- migrate:up
-- Structured answers, output guardrail and KPI tracking (orchestrator/answer_contract.py).
-- Runs automatically on a fresh volume (after 07); on an existing database apply it with:
--   docker exec -i bank_postgres psql -U postgres -d bank_aidb -v ON_ERROR_STOP=1 < sql/08_answer_contract.sql
-- Idempotent: safe to re-run. Apply BEFORE deploying the matching orchestrator, whose audit
-- insert writes these columns.

ALTER TABLE api.chat_audit_log
    ADD COLUMN IF NOT EXISTS ttft_ms              INTEGER,   -- request start -> first answer token
    ADD COLUMN IF NOT EXISTS cited_rule_id        TEXT,      -- the BIAN rule the customer was shown
    ADD COLUMN IF NOT EXISTS guardrail_violations TEXT[] NOT NULL DEFAULT '{}',
    ADD COLUMN IF NOT EXISTS model_id             TEXT,
    ADD COLUMN IF NOT EXISTS contract_version     TEXT;

-- GUARDRAIL_BLOCKED: the model answered but a figure or citation failed verification, so the
-- customer got the escalation message instead. Its rate is the model's raw misquote rate.
ALTER TABLE api.chat_audit_log DROP CONSTRAINT IF EXISTS chat_audit_log_execution_status_check;
ALTER TABLE api.chat_audit_log ADD CONSTRAINT chat_audit_log_execution_status_check
    CHECK (execution_status IN ('SUCCESS', 'ABSTAINED', 'GUARDRAIL_BLOCKED', 'ERROR'));

-- Daily KPI scorecard, against the targets in training/kpi_targets.json:
--   deflection_pct       SUCCESS / all inquiries                         target 70-85
--   misquote_caught_pct  GUARDRAIL_BLOCKED / answers the model produced  target < 0.1
--   ttft_p95_ms          95th percentile time-to-first-token             target < 250
CREATE OR REPLACE VIEW api.kpi_daily AS
SELECT date_trunc('day', created_at)::date                                    AS day,
       model_id,
       count(*)                                                               AS inquiries,
       round(100.0 * count(*) FILTER (WHERE execution_status = 'SUCCESS')
             / nullif(count(*), 0), 2)                                        AS deflection_pct,
       round(100.0 * count(*) FILTER (WHERE execution_status = 'GUARDRAIL_BLOCKED')
             / nullif(count(*) FILTER (WHERE execution_status IN ('SUCCESS', 'GUARDRAIL_BLOCKED')), 0),
             3)                                                               AS misquote_caught_pct,
       count(*) FILTER (WHERE execution_status = 'ABSTAINED')                 AS abstained,
       count(*) FILTER (WHERE execution_status = 'ERROR')                     AS errors,
       percentile_cont(0.95) WITHIN GROUP (ORDER BY ttft_ms)                  AS ttft_p95_ms,
       percentile_cont(0.95) WITHIN GROUP (ORDER BY latency_ms)               AS latency_p95_ms
FROM api.chat_audit_log
GROUP BY 1, 2;

GRANT SELECT ON api.kpi_daily TO mcp_assistant;

-- migrate:down
-- Not reversible. These migrations only add to the schema and grants; to go back, restore a backup.
