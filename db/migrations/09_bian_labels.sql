-- migrate:up
-- Renames two BIAN service-domain labels to their BIAN Service Landscape 14.0 names:
--   "Payment Execution" is obsolete in 14.0; its successor is "Payment Settlement".
--   "CreditCharge Card Financial Settlement" was never the name; it is "Card Financial Settlement".
-- Runs automatically on a fresh volume; on an existing database apply it with:
--   docker exec -i bank_postgres psql -U postgres -d bank_aidb -v ON_ERROR_STOP=1 < sql/09_bian_labels.sql
-- Idempotent. The domain is part of the embedded text, so the trigger queues each renamed rule for
-- re-embedding. Retired rules keep the label they were served with.

UPDATE core.bank_rulebook
   SET bian_domain = CASE bian_domain
           WHEN 'Payment Execution' THEN 'Payment Settlement'
           ELSE 'Card Financial Settlement'
       END
 WHERE bian_domain IN ('Payment Execution', 'CreditCharge Card Financial Settlement')
   AND retired_at IS NULL;

-- migrate:down
-- Not reversible. These migrations only add to the schema and grants; to go back, restore a backup.
