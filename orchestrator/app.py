import os
import time
import uuid
import hashlib
import threading
from contextlib import asynccontextmanager, contextmanager
from fastapi import FastAPI
from pydantic import BaseModel, Field
import psycopg2
from psycopg2.extras import RealDictCursor
from psycopg2.pool import ThreadedConnectionPool
import ollama

from answer_contract import (CONTRACT_VERSION, ACTION_ESCALATE, ESCALATION_TEXT, build_messages,
                             escalation_answer, parse_answer, response_schema, verify_answer)

# Required, no default: credentials never live in code. docker-compose.yml builds it from .env.
DB_URI = os.getenv("DB_URI")
OLLAMA_HOST = os.getenv("OLLAMA_HOST", "http://localhost:11434")
CONFIDENCE_THRESHOLD = float(os.getenv("CONFIDENCE_THRESHOLD", "0.70"))
# Connections are borrowed only for short DB steps, never across the LLM call, so a small
# pool serves many concurrent chats. Keep DB_POOL_MAX x replicas below Postgres max_connections.
# psycopg2 keeps only DB_POOL_MIN idle connections and closes the rest on return, so MIN
# defaults to MAX: a smaller MIN means reconnecting on every request during bursts.
DB_POOL_MAX = int(os.getenv("DB_POOL_MAX", "10"))
DB_POOL_MIN = int(os.getenv("DB_POOL_MIN", str(DB_POOL_MAX)))
EMBED_MODEL = "nomic-embed-text"
# The fine-tuned "rulebook-clerk" once trained (training/README.md); the base model until then.
CHAT_MODEL = os.getenv("CHAT_MODEL", "llama3.2:3b")
ANSWER_MAX_TOKENS = int(os.getenv("ANSWER_MAX_TOKENS", "320"))
# How many closest rules the model sees. Coverage exam, 160 real Axis and HDFC questions, rulebook-clerk-v3
# (runs in training/coverage/results/): with 2 rules the right rule is in the top 2 for 68.2% and the model
# cites an accepted rule for 77/129 answerable questions; with 4 rules 82.9% and 90/129 (13 questions only
# 4 gets right, none only 2). Not yet measured at 4: latency and cost. Default stays 2 until the KPI exam
# has been re-run with 4.
RETRIEVAL_K = int(os.getenv("RETRIEVAL_K", "2"))
# Keeping the model loaded between requests is what makes sub-250 ms time-to-first-token possible.
CHAT_KEEP_ALIVE = os.getenv("CHAT_KEEP_ALIVE", "30m")
# nomic-embed-text task prefix for questions; rules are embedded with "search_document: "
# (workers/embedding_worker.py). The scheme is part of the cache key so vectors cached
# under an older format are never reused.
QUERY_PREFIX = "search_query: "
QUERY_SCHEME = f"{EMBED_MODEL}|prefixed-v1"

client = ollama.Client(host=OLLAMA_HOST)

# Opened at startup, not import, so the module (and its tests) load without a database.
_pool = None
# ThreadedConnectionPool raises when empty; the semaphore makes callers wait their turn instead.
_pool_slots = threading.BoundedSemaphore(DB_POOL_MAX)


@asynccontextmanager
async def lifespan(_app):
    global _pool
    if not DB_URI:
        raise RuntimeError("DB_URI is not set; it is supplied by docker-compose.yml from .env")
    _pool = ThreadedConnectionPool(DB_POOL_MIN, DB_POOL_MAX, DB_URI)
    try:
        yield
    finally:
        _pool.closeall()


app = FastAPI(title="Bank Rulebook Translator MCP Gateway", lifespan=lifespan)


@contextmanager
def db_cursor():
    """Borrow a pooled connection for one transaction: commit on success, roll back on error.
    A connection that broke (e.g. Postgres restarted) is discarded rather than returned."""
    with _pool_slots:
        conn = _pool.getconn()
        try:
            with conn.cursor(cursor_factory=RealDictCursor) as cur:
                yield cur
            conn.commit()
        except Exception:
            try:
                conn.rollback()
            except psycopg2.Error:
                pass  # connection is dead; conn.closed is now set and it is discarded below
            raise
        finally:
            _pool.putconn(conn, close=bool(conn.closed))


class ChatRequest(BaseModel):
    session_id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    customer_tier: str = "standard_credit"
    vendor_id: str = "CHASE"
    query: str

def get_query_vector(cur, query_text: str):
    cache_key = f"{QUERY_SCHEME}\n{query_text.strip().lower()}"
    q_hash = hashlib.sha256(cache_key.encode("utf-8")).hexdigest()
    cur.execute("SELECT embedding FROM api.query_embedding_cache WHERE query_hash = %s AND expires_at > NOW();", (q_hash,))
    cached = cur.fetchone()
    if cached:
        return cached["embedding"]

    res = client.embeddings(model=EMBED_MODEL, prompt=QUERY_PREFIX + query_text)
    vec = res["embedding"]
    cur.execute("""
        INSERT INTO api.query_embedding_cache (query_hash, raw_query, model_id, embedding)
        VALUES (%s, %s, %s, %s::vector)
        ON CONFLICT (query_hash) DO NOTHING;
    """, (q_hash, query_text, QUERY_SCHEME, vec))
    return vec

def retrieve_rules(req: "ChatRequest"):
    """Embed the question (cached) and fetch the closest rules, in one short transaction."""
    with db_cursor() as cur:
        qvec = get_query_vector(cur, req.query)
        cur.execute("""
            SELECT rule_id, bian_domain, rule_title, clause_text,
                   1 - (embedding <=> %s::vector) AS similarity_score
            FROM api.rulebook_vw
            WHERE card_tier = %s AND vendor_id = %s AND embedding IS NOT NULL
            ORDER BY embedding <=> %s::vector ASC
            LIMIT %s;
        """, (qvec, req.customer_tier, req.vendor_id, qvec, RETRIEVAL_K))
        return cur.fetchall()


def generate_answer(rows, req: "ChatRequest", t0: float):
    """Stream one grammar-constrained answer. Returns (raw_json, ttft_ms)."""
    ttft_ms, parts = None, []
    stream = client.chat(
        model=CHAT_MODEL,
        messages=build_messages(rows, req.query, req.customer_tier),
        format=response_schema(rows, req.customer_tier),
        options={"temperature": 0, "num_predict": ANSWER_MAX_TOKENS},
        keep_alive=CHAT_KEEP_ALIVE,
        stream=True,
    )
    for chunk in stream:
        piece = chunk["message"]["content"]
        if piece and ttft_ms is None:
            ttft_ms = int((time.time() - t0) * 1000)
        parts.append(piece)
    return "".join(parts), ttft_ms


@app.post("/api/v1/chat")
def handle_chat(req: ChatRequest):
    t0 = time.time()
    status = "SUCCESS"
    matched_rules, scores, violations = [], [], []
    answer, ttft_ms = escalation_answer(req.customer_tier), None

    try:
        rows = retrieve_rules(req)  # connection is back in the pool before the LLM call
        if rows:
            matched_rules = [r["rule_id"] for r in rows]
            scores = [float(r["similarity_score"]) for r in rows]

        if not rows or scores[0] < CONFIDENCE_THRESHOLD:
            status = "ABSTAINED"  # step 1, the gatekeeper: no LLM call at all
        else:
            raw, ttft_ms = generate_answer(rows, req, t0)
            parsed, violations = parse_answer(raw)
            if parsed is not None:
                violations = verify_answer(parsed, rows, req.customer_tier, req.query)
            if violations:
                status = "GUARDRAIL_BLOCKED"  # step 4: never show an unverified figure
            elif parsed["action_required"] == ACTION_ESCALATE:
                status = "ABSTAINED"
            else:
                answer = parsed

    except Exception as e:
        status = "ERROR"
        violations = [f"ERROR: {str(e)[:300]}"]

    if status != "SUCCESS":
        answer = escalation_answer(req.customer_tier)
    final_text = answer["plain_english_explanation"]
    if status == "ERROR":
        final_text = "Internal retrieval error. " + ESCALATION_TEXT

    latency = int((time.time() - t0) * 1000)
    # Every request is audited (step 5); if this insert fails the request fails.
    with db_cursor() as cur:
        cur.execute("""
            INSERT INTO api.chat_audit_log (
                session_id, customer_tier, user_query, matched_rule_ids,
                similarity_scores, generated_response, execution_status, latency_ms,
                ttft_ms, cited_rule_id, guardrail_violations, model_id, contract_version
            ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s);
        """, (req.session_id, req.customer_tier, req.query, matched_rules, scores, final_text,
              status, latency, ttft_ms, answer["bian_rule_id"], violations, CHAT_MODEL,
              CONTRACT_VERSION))

    return {
        "status": status,
        "matched_rules": matched_rules,
        "similarity_score": scores[0] if scores else None,
        "latency_ms": latency,
        "ttft_ms": ttft_ms,
        "response": final_text,
        "answer": answer,
    }
