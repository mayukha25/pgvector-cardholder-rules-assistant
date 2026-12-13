# ArchiMate model: stage 1 review list

Credit Card Help Desk. Draft 0.1, 13 Dec 2026. Generated from `model.yaml` by `make_review.py`; do not edit by hand.

**319 elements and 511 relationships.** Every relationship passes the ArchiMate 3.2 relationship table (`check_model.py`: 0 errors, 0 warnings).

Reading guide: the status column uses the same words as the design documents. Built = in the code and tested. Partial = in the code with a named gap. Designed = decided, not in the code. Planned = after go-live or later. Bank or external = owned by the bank, not by the platform.

## 1. Element counts by layer

| Layer | Element types | Count |
|---|---|---|
| Motivation | Stakeholder 16, Driver 6, Goal 7, Outcome 6, Principle 6, Assessment 12, Constraint 4, Requirement 60 | 117 |
| Strategy | Capability 6, ValueStream 2, Resource 3, CourseOfAction 2, Value 1 | 14 |
| Business | BusinessActor 13, BusinessRole 4, BusinessCollaboration 1, BusinessEvent 2, BusinessProcess 11, BusinessService 4, Product 1, BusinessObject 20, Contract 2, Representation 1 | 59 |
| Application | ApplicationComponent 43, ApplicationInterface 6, ApplicationService 11, DataObject 10 | 70 |
| Technology | Node 6, SystemSoftware 6, CommunicationNetwork 1, Artifact 4, TechnologyService 3 | 20 |
| Implementation and migration | Plateau 6, Gap 3, WorkPackage 15, Deliverable 15 | 39 |

## Motivation

### Stakeholder (16)

| ID | Name | Status | Source | Notes |
|---|---|---|---|---|
| m-sh-sponsor | Executive sponsor |  | Overview 4 |  |
| m-sh-prod | Card products team (knowledge base owner) |  | Overview 4 |  |
| m-sh-ccops | Contact-centre operations |  | Overview 4 |  |
| m-sh-compl | Compliance |  | Overview 4 |  |
| m-sh-modelrisk | Model risk |  | Overview 4 |  |
| m-sh-dpo | Data protection officer |  | Overview 4 |  |
| m-sh-itsec | IT security and identity |  | Overview 4 |  |
| m-sh-infra | Infrastructure |  | Overview 4 |  |
| m-sh-integ | Bank integration team |  | Overview 4 |  |
| m-sh-aiprod | AI product owner |  | Overview 4 |  |
| m-sh-eng | Engineering |  | Overview 4 |  |
| m-sh-platown | Platform owner |  | Overview 4 |  |
| m-sh-rai | Responsible AI lead |  | Overview 4 |  |
| m-sh-ops | Operations |  | Overview 4 |  |
| m-sh-cardholder | Cardholders |  | Overview 4 |  |
| m-sh-rbi | Regulator (RBI) |  | Overview 4 |  |

### Driver (6)

| ID | Name | Status | Source | Notes |
|---|---|---|---|---|
| m-drv-docs | Card documents are long and hard to read |  | Overview 1.1 |  |
| m-drv-repeat | Contact centres answer the same questions repeatedly, at a cost per contact |  | Overview 1.1 |  |
| m-drv-wrong | Answers are inconsistent and can be wrong: complaint and conduct risk |  | Overview 1.1 |  |
| m-drv-manual | Keeping knowledge current is manual |  | Overview 1.1 |  |
| m-drv-trust | Proprietary data, bank trust and security |  | KFS discussion, hosting (D-01) | to confirm with the bank |
| m-drv-reg | Regulatory expectations on disclosure, data protection and AI (RBI, DPDP Act) |  | Plan 14; NFR-19; legal opinions not yet recorded | to confirm with the bank |

### Goal (7)

| ID | Name | Status | Source | Notes |
|---|---|---|---|---|
| m-g-correct | Correct answers, every time |  | Overview 1.2 |  |
| m-g-contacts | Fewer contacts for the contact centre |  | Overview 1.2 |  |
| m-g-strand | Never strand a customer |  | Overview 1.2 |  |
| m-g-instant | Instant answers |  | Overview 1.2 |  |
| m-g-cost | Economical at scale |  | Overview 1.2 |  |
| m-g-current | Always current |  | Overview 1.2 |  |
| m-g-safe | Protected customers and a compliant, accountable bank |  | Drafted from principles and NFR-11, 12, 14 to 16, 18, 19 | to confirm with the bank |

### Outcome (6)

| ID | Name | Status | Source | Notes |
|---|---|---|---|---|
| m-o-correct | 0 misquotes reaching customers; citation accuracy 99% or more |  | NFR-01, NFR-03 |  |
| m-o-deflect | Deflection 70% or more of answerable questions |  | NFR-04 |  |
| m-o-recall | Escalation recall 95% or more in every segment |  | NFR-05 |  |
| m-o-speed | First answer token below 250 ms at peak (95th percentile) |  | NFR-06 |  |
| m-o-cost | Compute cost of $0.002 or less per resolved inquiry |  | NFR-08 |  |
| m-o-fresh | A bank's change is live within the agreed objective (proposed 5 business days) |  | NFR-13, D-40 |  |

### Principle (6)

| ID | Name | Status | Source | Notes |
|---|---|---|---|---|
| m-p-data | Facts live in the bank's approved content, never in the model |  | Overview 1.3; NFR-17 |  |
| m-p-figures | Every figure is checked before it is shown |  | Overview 1.3 |  |
| m-p-bank | The bank stays in control: nothing goes live without its approval |  | Overview 1.3 |  |
| m-p-trace | Every answer is traceable to its approved clause, version, approver and source document |  | Overview 1.3; NFR-15 |  |
| m-p-people | People stay in charge: they approve content, take over exceptions and can stop the system |  | Overview 1.3; plan 7.4 |  |
| m-p-agents | AI agents propose; people and checks decide |  | Overview 1.3; FR-29 |  |

### Assessment (12)

| ID | Name | Status | Source | Notes |
|---|---|---|---|---|
| m-a-b01 | B-01 No authentication on the chat API |  | Plan register B-01 |  |
| m-a-b02 | B-02 The customer's bank and card come from the request body |  | Plan register B-02 |  |
| m-a-b03 | B-03 Database (5432) and model server (11434) published on the host network |  | Plan register B-03 |  |
| m-a-b04 | B-04 Customer questions stored unmasked, with no retention policy or privacy impact assessment |  | Plan register B-04 |  |
| m-a-b05 | B-05 No governed knowledge pipeline: extracted rules go straight to the live rulebook |  | Plan register B-05 |  |
| m-a-b06 | B-06 Card products are not separated within a bank |  | Plan register B-06 |  |
| m-a-b07 | B-07 Known content defects in the live rulebooks |  | Plan register B-07 |  |
| m-a-b08 | B-08 No intake from the bank's key facts process, so fee changes can go stale |  | Plan register B-08 |  |
| m-a-b09 | B-09 No production serving platform |  | Plan register B-09 |  |
| m-a-b10 | B-10 No end-to-end exam on real bank data has been passed |  | Plan register B-10 |  |
| m-a-b11 | B-11 No model risk approval |  | Plan register B-11 |  |
| m-a-b12 | B-12 No monitoring, incident response or tested rollback |  | Plan register B-12 |  |

### Constraint (4)

| ID | Name | Status | Source | Notes |
|---|---|---|---|---|
| m-c-cat | Go-live blocker: catalogue access (D-42) |  | D-43 |  |
| m-c-endpoint | Go-live blocker: the bank's content endpoint |  | D-43 |  |
| m-c-hosting | Go-live blocker: hosting profile decided (D-01) |  | D-43, D-01 |  |
| m-c-precedence | Go-live blocker: precedence rule between the two timelines (D-39), a bank legal decision |  | D-43, D-39 |  |

## Strategy

### Capability (6)

| ID | Name | Status | Source | Notes |
|---|---|---|---|---|
| s-cap-answer | Answer card questions from approved content |  | Overview 2 | to confirm with the bank |
| s-cap-govern | Govern and publish the bank's card knowledge |  | Plan 4 (knowledge pipeline) | to confirm with the bank |
| s-cap-assure | Assure AI quality and safety |  | Plan 7, 8 | to confirm with the bank |
| s-cap-protect | Protect customer data and conduct |  | NFR-11, 12, 19 | to confirm with the bank |
| s-cap-integrate | Integrate with the bank's systems |  | D-12, D-14, D-41, D-42 | to confirm with the bank |
| s-cap-operate | Host and operate the platform |  | D-01, D-08, D-25 | to confirm with the bank |

### ValueStream (2)

| ID | Name | Status | Source | Notes |
|---|---|---|---|---|
| s-vs-resolve | Resolve a card question |  | Overview 5 (how it works) | to confirm with the bank |
| s-vs-current | Keep card terms current |  | Plan 4; D-40 | to confirm with the bank |

### Resource (3)

| ID | Name | Status | Source | Notes |
|---|---|---|---|---|
| s-res-rulebook | Approved Bank Rulebook |  | D-35; contract Bank Rulebook v1 |  |
| s-res-model | Fine-tuned answer model (rulebook-clerk-v3, LoRA on Llama 3.2 3B) |  | Model Training Report; D-21 |  |
| s-res-exam | Coverage exam and test sets |  | training/coverage; D-32 |  |

### CourseOfAction (2)

| ID | Name | Status | Source | Notes |
|---|---|---|---|---|
| s-coa-pilot | Staff-assist pilot first, customer channels after |  | D-26 |  |
| s-coa-contract | Consume the bank's contract data; build no PDFs |  | D-37 |  |

### Value (1)

| ID | Name | Status | Source | Notes |
|---|---|---|---|---|
| s-val-trust | Correct, sourced answers that customers and the regulator can trust |  | Overview 1; principles | to confirm with the bank |

## Business

### BusinessActor (13)

| ID | Name | Status | Source | Notes |
|---|---|---|---|---|
| b-act-cardholder | Cardholder |  | Overview 3 | bank or external |
| b-act-prod | Card products team |  | Overview 4 | bank or external |
| b-act-ccops | Contact-centre operations |  | Overview 4 | bank or external |
| b-act-compl | Compliance |  | Overview 4 | bank or external |
| b-act-modelrisk | Model risk |  | Overview 4 | bank or external |
| b-act-dpo | Data protection officer |  | Overview 4 | bank or external |
| b-act-itsec | IT security and identity |  | Overview 4 | bank or external |
| b-act-integ | Bank integration team |  | Overview 4 | bank or external |
| b-act-aiprod | AI product owner |  | Overview 4 |  |
| b-act-eng | Engineering |  | Overview 4 |  |
| b-act-platown | Platform owner |  | Overview 4 |  |
| b-act-rai | Responsible AI lead |  | Overview 4 |  |
| b-act-ops | Operations |  | Overview 4 |  |

### BusinessRole (4)

| ID | Name | Status | Source | Notes |
|---|---|---|---|---|
| b-role-customer | Card customer asking a question |  | Overview 3 | bank or external |
| b-role-agent | Contact-centre agent |  | Overview 3 | bank or external |
| b-role-approver | Content approver |  | Overview 4; D-13 | bank or external |
| b-role-validator | Independent model validator |  | Overview 4 | bank or external |

### BusinessCollaboration (1)

| ID | Name | Status | Source | Notes |
|---|---|---|---|---|
| b-col-board | Go-live board |  | Plan 10; Overview 4 |  |

### BusinessEvent (2)

| ID | Name | Status | Source | Notes |
|---|---|---|---|---|
| b-ev-change | Bank changes card terms |  | D-40 | bank or external |
| b-ev-ask | Cardholder asks a question |  | Overview 3 | bank or external |

### BusinessProcess (11)

| ID | Name | Status | Source | Notes |
|---|---|---|---|---|
| b-pr-answer | Answer a card question |  | Overview 5; FR-01 |  |
| b-pr-handover | Hand over to a person with the reason |  | FR-11, FR-12 |  |
| b-pr-submit | Deliver card-product terms to the help desk |  | FR-15, FR-17 | bank or external |
| b-pr-check | Check and merge the submitted content |  | FR-19, FR-20 |  |
| b-pr-approve | Approve the content from a change summary |  | FR-22, FR-27 | bank or external |
| b-pr-publish | Publish approved content to customers |  | FR-22 |  |
| b-pr-quarantine | Quarantine defective content with a reason |  | FR-24 |  |
| b-pr-evidence | Review a case with its evidence |  | FR-30 | bank or external |
| b-pr-report | Report KPIs, quality and fairness |  | FR-32, FR-33 |  |
| b-pr-assure | Assure a release: exams, probes, independent review |  | FR-28; D-32, D-33 |  |
| b-pr-golive | Approve go-live and each launch step |  | Plan 10.2 |  |

### BusinessService (4)

| ID | Name | Status | Source | Notes |
|---|---|---|---|---|
| b-sv-answer | Card question answering |  | Overview 5 |  |
| b-sv-handover | Handover to staff with context |  | FR-11 |  |
| b-sv-validation | Content validation and status reporting to the bank |  | FR-19 |  |
| b-sv-evidence | Case evidence for contact-centre staff |  | FR-30 |  |

### Product (1)

| ID | Name | Status | Source | Notes |
|---|---|---|---|---|
| b-prod-helpdesk | Credit Card Help Desk |  | Overview 1 |  |

### BusinessObject (20)

| ID | Name | Status | Source | Notes |
|---|---|---|---|---|
| b-ob-kfs | Key Fact Statement content |  | Overview 2.1 | bank or external |
| b-ob-mitc | MITC content |  | Overview 2.1 | bank or external |
| b-ob-agreement | Cardmember agreement content |  | Overview 2.1 | bank or external |
| b-ob-guide | Membership or usage guide content |  | Overview 2.1 | bank or external |
| b-ob-submission | Card-product terms submission |  | D-37; contract card-product-terms/v1 |  |
| b-ob-rule | Rule unit: a clause with its figures |  | D-35 |  |
| b-ob-rulebook | Bank Rulebook: the rules in force |  | D-35 |  |
| b-ob-fee | Fee fact |  | Plan 6 (Fee Facts) |  |
| b-ob-product | Card product |  | FR-23; B-06 |  |
| b-ob-answer | Answer with its source clause |  | FR-06 |  |
| b-ob-handcase | Handover case: question, reason, context |  | FR-11 |  |
| b-ob-valrep | Validation report and status |  | FR-19 |  |
| b-ob-changesum | Change summary for the approver |  | FR-27 |  |
| b-ob-approval | Approval record |  | FR-22; NFR-15 |  |
| b-ob-audit | Audit record of a request |  | FR-31 |  |
| b-ob-termsmaster | Terms master: what is in force now |  | D-39 |  |
| b-ob-issued | Issued record: what each customer was given, and when |  | D-39 |  |
| b-ob-fingerprint | Document fingerprint (SHA-256) |  | D-38 |  |
| b-ob-kpi | KPI report |  | FR-32 |  |
| b-ob-examrep | Exam and independent validation report |  | FR-28; T9 |  |

### Contract (2)

| ID | Name | Status | Source | Notes |
|---|---|---|---|---|
| b-ct-intake | Inbound contract card-product-terms/v1 |  | D-37 |  |
| b-ct-knowledge | Knowledge contract of a published knowledge base |  | Plan 6 (M-16, M-17) |  |

### Representation (1)

| ID | Name | Status | Source | Notes |
|---|---|---|---|---|
| b-rp-pdf | Customer document as issued (the bank's PDF) |  | D-38; we build no PDFs | bank or external |

## Application

### ApplicationComponent (43)

| ID | Name | Status | Source | Notes |
|---|---|---|---|---|
| a-x-keyfacts | Key facts generation and document publication |  | D-37, D-40 | bank or external |
| a-x-apps | Customer app and website |  | Plan 4.11 | bank or external |
| a-x-desktop | Contact-centre desktop |  | Plan 4.11 | bank or external |
| a-x-gw | API gateway |  | Plan 4.11; B-01 | bank or external |
| a-x-idp | Identity provider |  | Plan 4.11 | bank or external |
| a-x-cardacct | Card-account system |  | D-02; B-02 | bank or external |
| a-x-ccs | Contact-centre system |  | FR-11 | bank or external |
| a-x-catalogue | Governance catalogue |  | D-41, D-42 | bank or external |
| a-x-monitor | Bank monitoring |  | Plan 4.11 | bank or external |
| a-x-bankai | The bank's own AI assistants and staff copilots |  | FR-35 | bank or external |
| a-c-api | Chat API (REST) | Partial | orchestrator/app.py POST /api/v1/chat; no authentication (B-01) |  |
| a-c-mask | Personal-data masking | Designed | B-04; NFR-12; not in the code |  |
| a-c-gate | Gatekeeper (match score at least 0.70) | Built | orchestrator/app.py CONFIDENCE_THRESHOLD |  |
| a-c-retrieve | Retrieval: top K rules from pgvector | Built | orchestrator/app.py RETRIEVAL_K=2; K=4 proposed (D-44) |  |
| a-c-gen | Answer generation | Built | orchestrator/app.py generate_answer |  |
| a-c-contract | Answer contract: question as data, figure, currency and tier check | Built | orchestrator/answer_contract.py; tests |  |
| a-c-meaning | Meaning check | Designed | M-43; not in the code |  |
| a-c-guard | Guard models (Prompt Guard, Llama Guard) | Designed | D-31; not in the code |  |
| a-c-audit | Audit logger | Partial | api.chat_audit_log; versioning partial; stores unmasked (B-04) |  |
| a-c-kpi | KPI reporting | Partial | daily KPI view exists; no daily report yet (FR-32) |  |
| a-c-embed | Embedding worker | Built | workers/embedding_worker.py |  |
| a-c-pipeline | Knowledge pipeline | Designed | B-05; D-37; knowledge pipeline stages |  |
| a-c-intake | Intake service and bank adapter | Designed | B-08; FR-15 to FR-19 |  |
| a-c-sensor | Change sensor | Designed | D-40; FR-17 |  |
| a-c-setlevel | Set-level step: merge duplicates, report disagreements | Designed | FR-20 |  |
| a-c-approver | Approver console | Designed | FR-22, FR-27; D-13 |  |
| a-c-publish | Publishing function | Designed | FR-22; D-35 |  |
| a-c-catalogue | Card Product Catalogue | Designed | B-06; FR-23 |  |
| a-c-governread | Governance read adapter, one per bank | Designed | D-41, D-42; go-live blocker |  |
| a-c-agentrt | Agent runtime and harness (platform core) | Designed | FR-25, FR-29; WP5 |  |
| a-c-boagents | Back-office agents: intake, verification, change summary, assurance | Designed | FR-26 to FR-28; WP7 |  |
| a-c-answeragent | Answer agent with read-only tools | Planned | FR-10; WP14; D-18 |  |
| a-c-router | Router between the fast path and the answer agent | Planned | T14.1 |  |
| a-c-triage | Triage agent | Planned | T14.7 |  |
| a-c-mcp | MCP server of help desk tools | Planned | FR-35; D-41 (premature as built item) |  |
| a-c-exam | Coverage exam and evaluation harness | Built | training/coverage_exam.py, evaluate.py |  |
| a-c-train | Model training pipeline (LoRA) | Built | training/ |  |
| a-c-evidence | Evidence view for contact-centre staff | Planned | FR-30 |  |
| a-c-calc | Deterministic calculator | Planned | FR-36 |  |
| a-c-persona | Personalisation | Planned | FR-37; D-10, D-45 |  |
| a-c-memory | Conversation memory with opt-in and expiry | Planned | FR-38; D-20 |  |
| a-c-voice | Voice input | Planned | FR-39 |  |
| a-c-spend | Spend summary | Planned | FR-40 |  |

### ApplicationInterface (6)

| ID | Name | Status | Source | Notes |
|---|---|---|---|---|
| a-i-rest | REST chat interface | Partial | FR-34; B-01 |  |
| a-i-intake | Contract intake endpoint (card-product-terms/v1) | Designed | D-37, D-14 |  |
| a-i-mcp | MCP interface | Planned | FR-35 |  |
| a-i-govread | Governance catalogue read interface | Designed | D-41 |  |
| a-i-approver | Approver interface | Designed | FR-22 |  |
| a-i-evidence | Evidence interface | Planned | FR-30 |  |

### ApplicationService (11)

| ID | Name | Status | Source | Notes |
|---|---|---|---|---|
| a-s-answer | Answer a card question | Partial | FR-01; no auth (B-01); real-data exam partial |  |
| a-s-retrieve | Find the approved rules | Built | retrieval over core.bank_rulebook |  |
| a-s-verify | Verify figures before showing | Built | FR-13; answer_contract.py |  |
| a-s-handover | Hand over with the reason | Built | FR-11 |  |
| a-s-intake | Receive and check bank content | Designed | FR-15, FR-19 |  |
| a-s-publish | Approve and publish content | Designed | FR-22 |  |
| a-s-catalog | Look up the card product | Designed | FR-23; D-02 |  |
| a-s-audit | Record and report every request | Partial | FR-31, FR-32 |  |
| a-s-govread | Read governance material | Designed | D-41 |  |
| a-s-evidence | Show case evidence | Planned | FR-30 |  |
| a-s-assure | Test and score a release | Built | training/coverage_exam.py |  |

### DataObject (10)

| ID | Name | Status | Source | Notes |
|---|---|---|---|---|
| a-d-rulebook | Live rulebook (core.bank_rulebook) | Built | sql/02_schema.sql |  |
| a-d-audit | Chat audit log (api.chat_audit_log) | Partial | sql/03_embeddings_api.sql; stores unmasked (B-04) |  |
| a-d-kpi | Daily KPI view (api.kpi_daily) | Built | sql/08_answer_contract.sql |  |
| a-d-source | Source corpus entry, as received with its checksum | Designed | target schema source |  |
| a-d-cand | Candidate rule unit with its embedding | Designed | target schema candidate |  |
| a-d-approved | Approved index entry | Designed | target schema approved |  |
| a-d-product | Card product record | Designed | FR-23 |  |
| a-d-submission | Contract submission (card-product-terms/v1) | Designed | D-37 |  |
| a-d-valrep | Validation report | Designed | FR-19 |  |
| a-d-conv | Conversation (opt-in, expiring) | Planned | FR-38 |  |

## Technology

### Node (6)

| ID | Name | Status | Source | Notes |
|---|---|---|---|---|
| t-n-app | Application host (containers) | Built | docker-compose.yml |  |
| t-n-db | Database server | Built | docker-compose.yml |  |
| t-n-model | Model server (GPU) | Built | Ollama locally; Linux NVIDIA GPU designed (B-09) |  |
| t-n-profA | Profile A: managed by us in India | Designed | D-01 open; D-25 |  |
| t-n-profB | Profile B: the bank's cloud account | Designed | D-01 open |  |
| t-n-profC | Profile C: the bank's data centre | Designed | D-01 open |  |

### SystemSoftware (6)

| ID | Name | Status | Source | Notes |
|---|---|---|---|---|
| t-ss-pg | PostgreSQL 18 with pgvector | Built | docker-compose.yml |  |
| t-ss-ollama | Ollama (local model runtime) | Built | docker-compose.yml |  |
| t-ss-vllm | vLLM (production model serving) | Designed | not in the code |  |
| t-ss-docker | Docker Compose | Built | docker-compose.yml |  |
| t-ss-k8s | Kubernetes | Designed | not in the code |  |
| t-ss-secrets | Secrets store | Designed | B-03; NFR-11 |  |

### CommunicationNetwork (1)

| ID | Name | Status | Source | Notes |
|---|---|---|---|---|
| t-net-priv | Private network, no public ports | Designed | B-03 |  |

### Artifact (4)

| ID | Name | Status | Source | Notes |
|---|---|---|---|---|
| t-art-img | Orchestrator container image | Built | orchestrator/Dockerfile |  |
| t-art-pkg | Versioned help desk package: infrastructure as code, runbooks, offline bundle | Designed | Plan 4.11; D-25 |  |
| t-art-model | rulebook-clerk-v3 model files (LoRA on Llama 3.2 3B) | Built | training/export_to_ollama.sh |  |
| t-art-embed | nomic-embed-text embedding model | Built | docker-compose.yml |  |

### TechnologyService (3)

| ID | Name | Status | Source | Notes |
|---|---|---|---|---|
| t-ts-infer | Model inference | Built | Ollama; vLLM designed |  |
| t-ts-vector | Vector search and storage | Built | PostgreSQL with pgvector |  |
| t-ts-host | Hosting platform with failover and recovery | Designed | NFR-09, NFR-10; B-09, B-12 |  |

## Implementation and migration

### Plateau (6)

| ID | Name | Status | Source | Notes |
|---|---|---|---|---|
| i-pl-base | Baseline: the prototype as built (commit e193a94, 12 Dec 2026) |  | Plan 'Code basis' |  |
| i-pl-pilot | Staff-assist pilot (first product release) |  | D-26; plan 4.1 (9.2) |  |
| i-pl-golive | Customer go-live (includes the pilot scope; excludes the answer agent) |  | Plan 10; WP0 to WP13 |  |
| i-pl-agent | Answer agent, session memory and MCP (platform release 2) |  | Plan 4.1; WP14; D-18 |  |
| i-pl-actions | Customer-facing actions (platform release 3) |  | D-17 |  |
| i-pl-domains | Other banking domains (platform release 4) |  | D-17 |  |

### Gap (3)

| ID | Name | Status | Source | Notes |
|---|---|---|---|---|
| i-gap-1 | Gap: baseline to pilot |  | Blockers B-01 to B-04, B-05 to B-08, B-10 (pilot task set) |  |
| i-gap-2 | Gap: pilot to customer go-live |  | Platform core (WP5), back-office agents (WP7), D-43 blockers |  |
| i-gap-3 | Gap: go-live to answer agent |  | WP14 |  |

### WorkPackage (15)

| ID | Name | Status | Source | Notes |
|---|---|---|---|---|
| i-wp0 | WP0 Mobilise and decide |  | eng_tasks.py WP0: 8 tasks, 5 in the pilot set |  |
| i-wp1 | WP1 Secure foundation |  | eng_tasks.py WP1: 16 tasks, 10 in the pilot set |  |
| i-wp2 | WP2 Knowledge pipeline: stages and knowledge bases |  | eng_tasks.py WP2: 16 tasks, 8 in the pilot set |  |
| i-wp3 | WP3 Intake checks and change detection |  | eng_tasks.py WP3: 6 tasks, 3 in the pilot set |  |
| i-wp4 | WP4 Card Product Catalogue, product scoping and Fee Facts |  | eng_tasks.py WP4: 5 tasks, 3 in the pilot set |  |
| i-wp5 | WP5 Control plane: the platform core (release 1) |  | eng_tasks.py WP5: 12 tasks, 0 in the pilot set |  |
| i-wp6 | WP6 Bank intake: from the bank's documents and data to the candidate store |  | eng_tasks.py WP6: 16 tasks, 5 in the pilot set |  |
| i-wp7 | WP7 Back-office agents on the platform |  | eng_tasks.py WP7: 8 tasks, 0 in the pilot set |  |
| i-wp8 | WP8 Serving plane: models, retrieval and the guardrail |  | eng_tasks.py WP8: 13 tasks, 6 in the pilot set |  |
| i-wp9 | WP9 Model assurance |  | eng_tasks.py WP9: 12 tasks, 7 in the pilot set |  |
| i-wp10 | WP10 Explainability and customer-facing behaviour |  | eng_tasks.py WP10: 4 tasks, 2 in the pilot set |  |
| i-wp11 | WP11 Operations: monitoring, release pipeline, capacity and recovery |  | eng_tasks.py WP11: 12 tasks, 5 in the pilot set |  |
| i-wp12 | WP12 Governance approval |  | eng_tasks.py WP12: 9 tasks, 2 in the pilot set |  |
| i-wp13 | WP13 Controlled launch of the help desk |  | eng_tasks.py WP13: 4 tasks, 1 in the pilot set |  |
| i-wp14 | WP14 After go-live: the answer agent, session memory and MCP |  | eng_tasks.py WP14: 11 tasks, 0 in the pilot set |  |

### Deliverable (15)

| ID | Name | Status | Source | Notes |
|---|---|---|---|---|
| i-d-mobilise | Baseline frozen and tagged; owners named; go-live board constituted |  | WP0 |  |
| i-d-secure | Secure foundation: authenticated, private, masked service |  | WP1 |  |
| i-d-pipeline | Knowledge pipeline and knowledge bases |  | WP2 |  |
| i-d-checks | Intake checks and change detection |  | WP3 |  |
| i-d-catalogue | Card Product Catalogue, product scoping and Fee Facts |  | WP4 |  |
| i-d-core | Platform core (control plane) |  | WP5 |  |
| i-d-intake | Bank intake: contract data to the candidate store |  | WP6 |  |
| i-d-agents | Back-office agents on the platform |  | WP7 |  |
| i-d-serving | Serving plane: models, retrieval and the guardrail |  | WP8 |  |
| i-d-assurance | Model assurance on real data |  | WP9 |  |
| i-d-explain | Explainability and customer-facing behaviour |  | WP10 |  |
| i-d-ops | Operational readiness: monitoring, release pipeline, recovery |  | WP11 |  |
| i-d-govern | Governance approval: model card, validation, privacy impact assessment |  | WP12 |  |
| i-d-launch | Controlled launch: shadow, then canary 5%, 25%, 100% |  | WP13 |  |
| i-d-answer | Answer agent, session memory and MCP server |  | WP14 |  |

### Requirement trace (60)

Each requirement is realised by the element shown and serves the goal or outcome shown. The mapping is ours, drawn from the requirement text; the bank should confirm it.

| ID | Group | Priority | Status today (NFR: verdict) | Realised by | Serves |
|---|---|---|---|---|---|
| FR-01 | Answering | Must | Partial | Answer a card question (a-s-answer) | Correct answers, every time |
| FR-02 | Answering | Must | Partial | Answer a card question (a-s-answer) | Correct answers, every time |
| FR-03 | Answering | Must | Built | Verify figures before showing (a-s-verify) | Correct answers, every time |
| FR-04 | Answering | Must | Planned | Answer a card question (a-s-answer) | Correct answers, every time |
| FR-05 | Answering | Should | Planned | Answer a card question (a-s-answer) | Correct answers, every time |
| FR-06 | Answering | Must | Partial | Answer a card question (a-s-answer) | Correct answers, every time |
| FR-07 | Answering | Must | Planned | Answer a card question (a-s-answer) | Correct answers, every time |
| FR-08 | Answering | Must | Built | Answer contract: question as data, figure, currency and tier check (a-c-contract) | Correct answers, every time |
| FR-09 | Answering | Must | Partial | Answer a card question (a-s-answer) | Correct answers, every time |
| FR-10 | Answering | Should | Planned | Answer agent with read-only tools (a-c-answeragent) | Correct answers, every time |
| FR-11 | Escalation and safety | Must | Built | Hand over with the reason (a-s-handover) | Never strand a customer |
| FR-12 | Escalation and safety | Must | Partial | Hand over with the reason (a-s-handover) | Never strand a customer |
| FR-13 | Escalation and safety | Must | Built | Verify figures before showing (a-s-verify) | Protected customers and a compliant, accountable bank |
| FR-14 | Escalation and safety | Must | Partial | Answer contract: question as data, figure, currency and tier check (a-c-contract) | Protected customers and a compliant, accountable bank |
| FR-41 | Escalation and safety | Must | Planned | Guard models (Prompt Guard, Llama Guard) (a-c-guard) | Protected customers and a compliant, accountable bank |
| FR-15 | Bank content intake | Must | Partial | Receive and check bank content (a-s-intake) | Always current |
| FR-16 | Bank content intake | Should | Planned | Receive and check bank content (a-s-intake) | Always current |
| FR-17 | Bank content intake | Must | Planned | Contract intake endpoint (card-product-terms/v1) (a-i-intake) | Always current |
| FR-18 | Bank content intake | Should | Planned | Intake service and bank adapter (a-c-intake) | Always current |
| FR-19 | Bank content intake | Must | Planned | Receive and check bank content (a-s-intake) | Always current |
| FR-20 | Bank content intake | Should | Planned | Set-level step: merge duplicates, report disagreements (a-c-setlevel) | Always current |
| FR-21 | Bank content intake | Must | Partial | Knowledge pipeline (a-c-pipeline) | Always current |
| FR-22 | Approval and catalogue | Must | Planned | Approve and publish content (a-s-publish) | Correct answers, every time |
| FR-23 | Approval and catalogue | Must | Planned | Look up the card product (a-s-catalog) | Correct answers, every time |
| FR-24 | Approval and catalogue | Should | Planned | Knowledge pipeline (a-c-pipeline) | Correct answers, every time |
| FR-25 | Agentic AI Platform: back-office agents | Must | Planned | Agent runtime and harness (platform core) (a-c-agentrt) | Always current |
| FR-26 | Agentic AI Platform: back-office agents | Should | Planned | Back-office agents: intake, verification, change summary, assurance (a-c-boagents) | Correct answers, every time |
| FR-27 | Agentic AI Platform: back-office agents | Should | Planned | Back-office agents: intake, verification, change summary, assurance (a-c-boagents) | Always current |
| FR-28 | Agentic AI Platform: back-office agents | Should | Planned | Back-office agents: intake, verification, change summary, assurance (a-c-boagents) | Always current |
| FR-29 | Agentic AI Platform: back-office agents | Must | Planned | Agent runtime and harness (platform core) (a-c-agentrt) | Protected customers and a compliant, accountable bank |
| FR-30 | Contact-centre tools, audit and reporting | Should | Planned | Show case evidence (a-s-evidence) | Fewer contacts for the contact centre |
| FR-31 | Contact-centre tools, audit and reporting | Must | Partial | Record and report every request (a-s-audit) | Protected customers and a compliant, accountable bank |
| FR-32 | Contact-centre tools, audit and reporting | Must | Partial | Record and report every request (a-s-audit) | Fewer contacts for the contact centre |
| FR-33 | Contact-centre tools, audit and reporting | Should | Partial | Record and report every request (a-s-audit) | Protected customers and a compliant, accountable bank |
| FR-34 | Integration interfaces | Must | Partial | REST chat interface (a-i-rest) | Fewer contacts for the contact centre |
| FR-35 | Integration interfaces | Should | Planned | MCP interface (a-i-mcp) | Fewer contacts for the contact centre |
| FR-36 | Enhancements | Could | Planned | Deterministic calculator (a-c-calc) | Correct answers, every time |
| FR-37 | Enhancements | Could | Planned | Personalisation (a-c-persona) | Fewer contacts for the contact centre |
| FR-38 | Enhancements | Could | Planned | Conversation memory with opt-in and expiry (a-c-memory) | Fewer contacts for the contact centre |
| FR-39 | Enhancements | Could | Planned | Voice input (a-c-voice) | Fewer contacts for the contact centre |
| FR-40 | Enhancements | Could | Planned | Spend summary (a-c-spend) | Fewer contacts for the contact centre |
| NFR-01 | Accuracy | NFR | Met | Verify figures before showing (a-s-verify) | 0 misquotes reaching customers; citation accuracy 99% or more |
| NFR-02 | Accuracy | NFR | Not met | Verify figures before showing (a-s-verify) | 0 misquotes reaching customers; citation accuracy 99% or more |
| NFR-03 | Accuracy | NFR | Met | Answer a card question (a-s-answer) | 0 misquotes reaching customers; citation accuracy 99% or more |
| NFR-04 | Usefulness | NFR | Partial | Answer a card question (a-s-answer) | Deflection 70% or more of answerable questions |
| NFR-05 | Safety | NFR | Not met | Hand over with the reason (a-s-handover) | Escalation recall 95% or more in every segment |
| NFR-06 | Performance | NFR | Partial | Model inference (t-ts-infer) | First answer token below 250 ms at peak (95th percentile) |
| NFR-07 | Performance | NFR | Not met | Answer agent with read-only tools (a-c-answeragent) | First answer token below 250 ms at peak (95th percentile) |
| NFR-08 | Cost | NFR | Met | Model inference (t-ts-infer) | Compute cost of $0.002 or less per resolved inquiry |
| NFR-09 | Availability | NFR | Not met | Hosting platform with failover and recovery (t-ts-host) | Instant answers |
| NFR-10 | Scalability | NFR | Not met | Hosting platform with failover and recovery (t-ts-host) | Instant answers |
| NFR-11 | Security | NFR | Not met | API gateway (a-x-gw); Private network, no public ports (t-net-priv) | Protected customers and a compliant, accountable bank |
| NFR-12 | Privacy | NFR | Not met | Personal-data masking (a-c-mask) | Protected customers and a compliant, accountable bank |
| NFR-13 | Data freshness | NFR | Not met | Change sensor (a-c-sensor) | A bank's change is live within the agreed objective (proposed 5 business days) |
| NFR-14 | Fairness | NFR | Not met | Coverage exam and evaluation harness (a-c-exam) | Protected customers and a compliant, accountable bank |
| NFR-15 | Explainability | NFR | Partial | Record and report every request (a-s-audit) | Protected customers and a compliant, accountable bank |
| NFR-16 | Auditability | NFR | Partial | Record and report every request (a-s-audit) | Protected customers and a compliant, accountable bank |
| NFR-17 | Maintainability | NFR | Met | Knowledge pipeline (a-c-pipeline) | Always current |
| NFR-18 | Deployability | NFR | Partial | Profile A: managed by us in India (t-n-profA); Profile B: the bank's cloud account (t-n-profB); Profile C: the bank's data centre (t-n-profC) | Protected customers and a compliant, accountable bank |
| NFR-19 | Compliance | NFR | Not met | Approve go-live and each launch step (b-pr-golive) | Protected customers and a compliant, accountable bank |

## Migration view in words

Plateau order: baseline, then the staff-assist pilot (D-26), then customer go-live, then the answer agent, then customer-facing actions, then other banking domains.

| Deliverable | Work package | Realises plateau |
|---|---|---|
| Baseline frozen and tagged; owners named; go-live board constituted | WP0 | Customer go-live; Staff-assist pilot [pilot scope: 5 of 8 tasks] |
| Secure foundation: authenticated, private, masked service | WP1 | Customer go-live; Staff-assist pilot [pilot scope: 10 of 16 tasks] |
| Knowledge pipeline and knowledge bases | WP2 | Customer go-live; Staff-assist pilot [pilot scope: 8 of 16 tasks] |
| Intake checks and change detection | WP3 | Customer go-live; Staff-assist pilot [pilot scope: 3 of 6 tasks] |
| Card Product Catalogue, product scoping and Fee Facts | WP4 | Customer go-live; Staff-assist pilot [pilot scope: 3 of 5 tasks] |
| Platform core (control plane) | WP5 | Customer go-live |
| Bank intake: contract data to the candidate store | WP6 | Customer go-live; Staff-assist pilot [pilot scope: 5 of 16 tasks] |
| Back-office agents on the platform | WP7 | Customer go-live |
| Serving plane: models, retrieval and the guardrail | WP8 | Customer go-live; Staff-assist pilot [pilot scope: 6 of 13 tasks] |
| Model assurance on real data | WP9 | Customer go-live; Staff-assist pilot [pilot scope: 7 of 12 tasks] |
| Explainability and customer-facing behaviour | WP10 | Customer go-live; Staff-assist pilot [pilot scope: 2 of 4 tasks] |
| Operational readiness: monitoring, release pipeline, recovery | WP11 | Customer go-live; Staff-assist pilot [pilot scope: 5 of 12 tasks] |
| Governance approval: model card, validation, privacy impact assessment | WP12 | Customer go-live; Staff-assist pilot [pilot scope: 2 of 9 tasks] |
| Controlled launch: shadow, then canary 5%, 25%, 100% | WP13 | Customer go-live; Staff-assist pilot [pilot scope: 1 of 4 tasks] |
| Answer agent, session memory and MCP server | WP14 | Answer agent, session memory and MCP |

## Relationship counts

| Type | Count |
|---|---|
| Realization | 263 |
| Association | 64 |
| Serving | 37 |
| Flow | 29 |
| Assignment | 28 |
| Access | 28 |
| Aggregation | 21 |
| Composition | 15 |
| Influence | 13 |
| Triggering | 13 |

