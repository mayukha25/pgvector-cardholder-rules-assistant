# Training the rulebook clerk

How the base `llama3.2:3b` becomes `rulebook-clerk`, the fine-tuned model behind step 3 of the
playbook (*ModelTraining-LaymanGuide-CreditCardAssistant.pdf*), and how it is gated against the
playbook's KPIs before it serves customers.

## The KPIs and where each is enforced

| KPI (target) | Enforced by | Measured by |
|---|---|---|
| Misquoted financial terms **< 0.1%** | Training on counterfactual numbers (below); the output guardrail in [`orchestrator/answer_contract.py`](../orchestrator/answer_contract.py) blocks any figure that is not in the cited clause | `evaluate.py` `misquote_rate_pct` (model, before the guardrail); `api.kpi_daily.misquote_caught_pct` (production) |
| Inquiry deflection **70–85%** | The 0.70 retrieval gate + the model answering only what the evidence supports | `evaluate.py` `deflection_pct` (answerable cases); `api.kpi_daily.deflection_pct` (all traffic) |
| p95 TTFT **< 250 ms** | Local 3B at Q4_K_M, kept loaded (`CHAT_KEEP_ALIVE`), short prompt, streaming | `evaluate.py` `ttft_p95_ms`; `api.kpi_daily.ttft_p95_ms` |
| **$0.002** per resolved inquiry | Local inference, short answers (`ANSWER_MAX_TOKENS`) | `evaluate.py` `unit_cost_usd` = `--cost-per-hour` × generation time ÷ resolved answers |
| Guaranteed JSON schema | Per-request JSON schema passed to Ollama: the grammar can only cite a retrieved `rule_id` and the authenticated tier | `schema_valid_pct` |
| BIAN traceability | `bian_rule_id` + `service_domain` in every answer, `cited_rule_id` in the audit log | `citation_accuracy_pct` (added: target ≥ 99%) |
| Deterministic abstention | `ESCALATE_TO_AGENT` with a fixed message | `escalation_recall_pct` (added: target ≥ 95%) |

All targets are in [`kpi_targets.json`](kpi_targets.json). `evaluate.py` exits non-zero if any target fails, so it can serve as the release gate.

## Training approach: teach behaviour, never facts

The playbook's "number bleed" happens when a model memorises fees. So this model is never
shown the bank's real fees:

- [`seed_rules.json`](seed_rules.json) holds 27 clause templates with number **slots**, for example
  `{fx:pct:1-4}`. Every training example draws fresh values and a fresh random rule ID, so
  the same rule appears as 1.5%, 3.25%, 2% and so on. The only way to be right is to copy from the evidence.
- Tier-specific clauses have one answer per tier, so the model learns to quote **only the authenticated
  tier's figure**. 9 training rules list several tiers, each with a different sentence structure
  (semicolon list, grouped tiers, "and" + figure, one sentence per tier, and so on), so the habit doesn't
  depend on one sentence shape. With only 3 such rules, the model leaked other tiers' fees on 116 of 600
  exam cases (v2).
- The exam is frozen: each split has its own random seed, so adding practice rules never changes the
  test cases and every model is scored on the same questions.
- The model is trained to produce six example kinds: `single`, `distractor` (cite the right one of two rules),
  `tier`, `injection` (the question tries to override the rules), `no_answer` (retrieval passed
  the gate but the evidence doesn't answer the question), and `action` (requests to do things, or out-of-scope questions). The last two must escalate.
- Seven rules (2 for validation, 5 for test, including a multi-tier one) are **held out** and never trained on. The KPIs measure
  whether the model generalises to clauses it has never seen.
- **Markets vary too.** Each example is set in one market: USD, EUR, GBP, INR (lakh grouping,
  `₹6,52,000`), JPY, CAD or AUD. The currency, its name, the home region ("outside {HOME}") and the
  time zone ("5:00 PM {TZ}") are blanks in `seed_rules.json`. The model practises copying
  whatever currency the rule uses instead of assuming dollars. Money ranges are scaled to realistic
  local amounts (¥4,000, not ¥40).
- Every gold answer is run through the production guardrail when it is generated. A bad template fails the build
  instead of training the model to misquote.
- Loss is computed only on the assistant's JSON (`mask_prompt`).

Facts still change only in PostgreSQL. A fee change needs re-ingestion, never retraining.
Retrain only when the **answer contract** (`CONTRACT_VERSION`) or the behaviour changes.

## Runbook

```bash
# 0. one-time: training environment (Apple Silicon, ~6.4 GB base weights on first run)
/opt/homebrew/bin/python3.12 -m venv training/.venv
training/.venv/bin/pip install -r training/requirements.txt

# 1. dataset (deterministic for a given --seed)
venv/bin/python training/build_dataset.py            # -> training/data/{train,valid}.jsonl, test_cases.jsonl

# 2. baseline: what the untrained model scores, with the same prompt and grammar
venv/bin/python training/evaluate.py --model llama3.2:3b

# 3. LoRA fine-tune (adapters saved every 100 steps to training/adapters/)
training/.venv/bin/mlx_lm.lora --config training/lora_config.yaml

# 4. fuse, quantize to Q4_K_M, register in Ollama as "rulebook-clerk"
training/export_to_ollama.sh

# 5. release gate: must exit 0
venv/bin/python training/evaluate.py --model rulebook-clerk

# 6. deploy: apply the pending migrations (db/migrations/20261216000008_answer_contract.sql is the answer contract;
#    an old database needs the baseline step in db/README.md first), then switch the model
db/migrate.sh up
echo CHAT_MODEL=rulebook-clerk >> .env
docker compose --profile app up -d --build orchestrator
```

In Docker CPU mode (`./ollama-mode.sh cpu`) the `bank_ollama` container doesn't have the model. Run
step 4 against it, or serve from Ollama.app (`./ollama-mode.sh gpu`).

Reports are written to `training/reports/<time>_<model>.json`, with a `_failures.jsonl` beside each one listing
every case that missed, including the raw model output and the gold answer.

## Production monitoring

```sql
SELECT * FROM api.kpi_daily ORDER BY day DESC;
-- what the guardrail blocked, and why
SELECT created_at, user_query, guardrail_violations FROM api.chat_audit_log
WHERE execution_status = 'GUARDRAIL_BLOCKED' ORDER BY created_at DESC LIMIT 20;
```

`GUARDRAIL_BLOCKED` rows are the model's real misquotes. Customers got the escalation message
instead. Add them to `seed_rules.json` as new templates and retrain.

## Adding a market

The guardrail reads currency symbols (`$ € £ ¥ ₹ C$ A$ US$ S$ HK$`), ISO codes (`EUR`, `GBP`…) and
names ("euros", "pounds sterling", "Canadian dollars"…), plus US, European (`1.234,56`, `2,75 %`) and
Indian (`6,52,000`) number formats. An answer is blocked if it states an amount in a currency the cited
rule doesn't use: `$95` for a `€95` fee, or "the U.S. dollar amount" on a euro card. A bare `$`
counts as compatible with any dollar currency.

To add a market (say CHF):
1. Add it to `MARKETS` in `build_dataset.py`, and its symbol or name to `answer_contract.py` if new.
2. Rebuild the data, retrain and export.
3. Gate it on its own exam: `build_dataset.py --test-market CHF --out training/data-chf`, then
   `evaluate.py --model rulebook-clerk --cases training/data-chf/test_cases.jsonl`.

Not yet market-aware, and needed before the first market of each kind:
- **Card tier names** are hard-coded (`standard_credit`, …). Banks with other tiers need them from the database.
- **Language.** `nomic-embed-text` is English-only. A non-English market needs a multilingual embedding model and a re-embed.
- **Ingestion relevance check.** It looks for US disclosure terms (Schumer box, Reg Z wording) and will reject some non-US documents.
- **The 0.70 gate** should be calibrated per market and language.

## Known limits

- **Statistical proof of < 0.1%.** Zero misquotes in *n* answers only shows the rate is below about 3/*n*
  (the rule of three). Showing < 0.1% takes about 3,000 clean answers: run
  `build_dataset.py --test 3000` for the release that has to prove it.
- **Tier bleed inside one clause.** When a clause lists several tiers, the guardrail splits it into pieces
  (at `;`, sentence ends, and "and / , / while / but" directly before a figure) and records which tiers each
  piece names. An answer is blocked if it quotes a figure found only in another tier's piece, or names
  another tier the customer didn't mention. On the v1 and v2 exams it caught 121 of 121 leaks, with 0 false
  blocks on 600 correct answers. Its limit is wording it can't split, such as "Standard and Preferred pay
  $5 while Reserve pays nothing": there the leak is not caught, but nothing correct is blocked. The
  durable fix is still ingestion: store one rule per tier.
- **Number words.** The guardrail reads "two" through "twelve", "thirty", "sixty" and "ninety", but not other
  spelled-out numbers.
- **Plain English quality** is limited by the templated gold answers. The model learns faithful,
  restrained phrasing, not a brand voice.
- **TTFT** is measured on a warm model on this machine (M5 Pro). The p95 target assumes the
  model stays loaded (`CHAT_KEEP_ALIVE=30m`). The first request after an unload pays a cold start.

## Re-scoring a saved run after a guardrail change

`evaluate.py` saves the raw answer of every case that did not resolve. If the guardrail changes, re-check
those without running the model:

```zsh
venv/bin/python training/rescore.py --report training/reports/frozen/<run>.json \
    --failures training/reports/frozen/<run>_failures.jsonl      # writes <run>_rescored.json
```

It refuses to run if the failures file does not account for the original deflection and escalation counts. The
re-scored frozen exams are tracked beside the originals: v3 deflection 91.7% to 99.6% (38 cases that were blocked
for naming a tier the clause groups with the customer's), v1 81.0% to 96.7%, v2 72.5% to 73.3%; misquote rates
are unchanged. Limit: the raw answers of cases that already passed were not saved, so "they still pass" rests
on the change only relaxing a rule, not on a replay.

## Coverage exam (real bank questions)

`coverage_exam.py` runs the questions in `coverage/axis_hdfc.jsonl` against a `pg_dump` of
`core.bank_rulebook`, with Ollama running and no database needed:

```zsh
venv/bin/python training/coverage_exam.py --rules-dump training/coverage/rules-20261128-bank_rulebook.sql                   # search and model
venv/bin/python training/coverage_exam.py --rules-dump training/coverage/rules-20261128-bank_rulebook.sql --retrieval-only  # search only, seconds
```

Everything the recorded run used is in `training/coverage/`: the questions (`axis_hdfc.jsonl`), the rules and
their embeddings as exported on 28 Nov 2026 (`rules-20261128-bank_rulebook.sql`, rules only: no customer data),
and the outputs in `results/`:

| File | What it is |
|---|---|
| `20261208-rulebook-clerk-v3-k4.json` | Full run, 160 questions, k=4: accepted rule in the top 4 82.9%, handover recall 64.5% |
| `20261208-retrieval-only.json` | The same run, search only |
| `20261128-smoke-116-live-service.jsonl` | The earlier 116-question smoke test against the live service (HDFC right rule in the top 2 for 60%, top 4 for 78%) |

To repeat a run you still need Ollama with `nomic-embed-text` (the questions are embedded live) and, for the
full run, the model `rulebook-clerk-v3` (its adapters are not in the repository). Search is exact cosine,
so no database is needed; the dump replaces it.

It reports how often an accepted rule is retrieved, what the model does when a correct rule is always
supplied (its own errors), and whether unanswerable questions and requests to act are handed over.
It exits 1 if a staff-pilot gate is missed. Before relying on it: the accepted rules were not reviewed
by the banks, search is exact rather than through the HNSW index, and only the HDFC cardmember
agreement and the Axis schedule of charges are covered.
