<!-- markdownlint-disable MD024 MD029 MD031 MD033 MD040 -->
# AML Passport — Implementation Prompts

> Reference documents: `docs/prd.md` · `docs/sprint_plan.md`
> Use these prompts sequentially with an AI coding assistant to implement each sprint.

---

## How to Use

1. Start a **new conversation** for each sprint.
2. Paste the **Context Block** first, then the **Sprint Prompt**.
3. Paste the **Verification Prompt** at the end of each sprint to validate delivery.

---

## Context Block (paste at start of every sprint)

```text
You are a senior Python engineer building the AML Passport system for India-origin
cross-border payments. The system computes AML risk once and exports a verifiable
proof (ZKP + ECDSA signature) so foreign banks can validate it without recomputing.

Tech stack (Python-only):
- API:      FastAPI (Python 3.11)
- ML:       XGBoost, PyTorch, DGL
- Crypto:   cryptography, snarkjs (via subprocess)
- DB:       PostgreSQL 16 (SQLAlchemy 2.0 async + asyncpg)
- Cache:    Redis 7
- Queue:    Apache Kafka (aiokafka)
- FL:       Flower (flwr)
- Logging:  structlog (JSON output)
- Testing:  pytest, pytest-asyncio, httpx

Repository root: aml-passport/
Monorepo layout is defined in docs/sprint_plan.md §1.1.
Follow the modular folder structure — one folder per service under services/.
Keep shared Pydantic schemas in shared/schemas/.

Rules:
- Never break an existing working endpoint.
- Each file must have a module-level docstring.
- All endpoints must return structured error responses (error_code, message, trace_id).
- Use async/await throughout.
```

---

## Sprint 0 — Runnable Skeleton

### Prompt

```text
Implement Sprint 0 of the AML Passport system (v0.1.0).

Goal: A minimal, runnable FastAPI service — deployable with docker-compose up.

Deliver exactly:

1. services/aml-engine/main.py
   - FastAPI app with lifespan handler
   - Mount router from routers/score.py
   - Startup: configure structlog JSON logging and OpenTelemetry tracing

2. services/aml-engine/routers/score.py
   - POST /aml/score  → calls dummy_score(), returns ScoreResponse
   - GET  /health     → returns {"status": "ok", "version": "0.1.0"}

3. services/aml-engine/schemas/score_schemas.py
   - ScoreRequest: sender_id, receiver_id, amount, currency, destination
   - ScoreResponse: request_id (UUID), risk_score (float), risk_band (LOW/MEDIUM/HIGH),
                    recommended_action (APPROVE/REVIEW/REJECT), processing_ms (int)

4. services/aml-engine/models/scorer.py
   - dummy_score(request: ScoreRequest) -> float
   - Always returns 0.05; derives risk_band and recommended_action

5. services/aml-engine/core/logging.py
   - configure_logging() sets up structlog with JSON renderer

6. services/aml-engine/core/tracing.py
   - configure_tracing() sets up OpenTelemetry with console exporter (dev)

7. services/aml-engine/Dockerfile
   - Python 3.11-slim, non-root user, uvicorn entrypoint

8. docker-compose.yml (repo root)
   - aml-engine service, port 8000, hot-reload volume

9. tests/unit/test_scorer.py
   - Test dummy_score returns 0.05
   - Test risk_band is LOW for score=0.05

After writing all files, show me how to run:
  docker-compose up
  curl -X POST http://localhost:8000/aml/score -H "Content-Type: application/json" \
    -d '{"sender_id":"A1","receiver_id":"B1","amount":500,"currency":"USD","destination":"US"}'
```

### Verification Prompt

```text
Verify Sprint 0 acceptance criteria:
1. Run: pytest tests/unit/test_scorer.py -v  → must pass
2. Confirm POST /aml/score returns HTTP 200 with keys: request_id, risk_score, risk_band,
   recommended_action, processing_ms
3. Confirm GET /health returns {"status":"ok"}
4. Confirm logs are JSON-formatted (structlog)
```

---

## Sprint 1 — Rule-Based Scorer

### Prompt

```text
Implement Sprint 1 of the AML Passport system (v0.2.0).
Sprint 0 is already complete — do NOT modify existing endpoints or schemas,
only extend them.

Goal: Replace dummy_score() with a configurable rule-based AML engine.

Deliver:

1. services/aml-engine/config/rules.yaml
   Define at minimum 5 rules:
   - round_amount: WARN if amount mod 1000 == 0 and amount >= 1000
   - geo_risk: CRITICAL if destination in [IR, KP, SY, MM, BY]
   - velocity: WARN if sender makes > 5 transactions in 1 hour (in-memory counter)
   - new_account: WARN if sender_id starts with "NEW_" (mock)
   - high_amount: CRITICAL if amount > 50000

2. services/aml-engine/models/rule_engine.py
   - RuleEngine class: loads rules.yaml, exposes evaluate(features) -> list[RuleFlag]
   - Hot-reloadable: re-reads YAML if file mtime changes

3. services/aml-engine/models/feature_extractor.py
   - FeatureExtractor.extract(request: ScoreRequest) -> dict
   - Derives: round_amount_flag, geo_risk_score, velocity_1h, new_account_flag, high_amount_flag

4. services/aml-engine/models/velocity_counter.py
   - In-memory dict: {sender_id: deque of timestamps}
   - get_count(sender_id, window_seconds) -> int

5. Update schemas/score_schemas.py — add to ScoreResponse:
   - confidence: float  (rule-based: 1.0 if any CRITICAL, 0.7 if WARN, 0.5 if no flags)
   - flags: list[RuleFlag]

6. New schema: RuleFlag
   - rule_id: str, severity: Literal["INFO","WARN","CRITICAL"], description: str

7. Update routers/score.py
   - Inject RuleEngine and FeatureExtractor (FastAPI dependency injection)
   - Replace dummy_score call with RuleEngine.evaluate()

8. tests/unit/test_rule_engine.py
   - One test per rule: verify correct flag triggered
   - Test no flags for a clean transaction

After all files, show example request to a high-risk country and expected response.
```

### Verification Prompt

```text
Verify Sprint 1 acceptance criteria:
1. pytest tests/unit/test_rule_engine.py -v  → all pass
2. POST /aml/score with destination=IR → risk_band=HIGH, flags contains geo_risk CRITICAL
3. POST /aml/score with amount=5000 → flags contains round_amount WARN
4. POST /aml/score with clean transaction → flags=[], risk_band=LOW
5. Confirm p99 response time < 50ms using: time curl ...
```

---

## Sprint 2 — Persistence Layer

### Prompt

```text
Implement Sprint 2 of the AML Passport system (v0.3.0).
Sprints 0 and 1 are complete — do NOT break existing functionality.

Goal: Persist every score event to PostgreSQL. Enable retrieval by request_id.

Deliver:

1. shared/schemas/db_models.py
   - SQLAlchemy ORM model: ScoreEvent
     Columns: request_id (UUID PK), sender_id, receiver_id, amount (Decimal),
     currency, destination, risk_score (Decimal), risk_band, flags (JSON),
     recommended_action, processing_ms, created_at (TIMESTAMPTZ)

2. services/aml-engine/db/session.py
   - create_async_engine with asyncpg
   - get_db() async dependency that yields AsyncSession
   - Database URL from env: DATABASE_URL

3. services/aml-engine/db/migrations/ (Alembic)
   - alembic.ini, env.py, initial migration for score_events table
   - Index on sender_id

4. services/aml-engine/db/repository/score_repo.py
   - save_score_event(session, event_data: dict) -> None
   - get_score_event(session, request_id: UUID) -> ScoreEvent | None

5. Update routers/score.py
   - After scoring, persist to DB using score_repo.save_score_event()
   - New endpoint: GET /aml/score/{request_id}
     → 200 with ScoreResponse if found, 404 with error_code=NOT_FOUND if not

6. Update docker-compose.yml
   - Add postgres:16 service with POSTGRES_DB=aml_passport, POSTGRES_USER=aml
   - Add DATABASE_URL env to aml-engine

7. tests/integration/test_persistence.py
   - Use pytest-asyncio + test DB (SQLite async or dedicated test PG)
   - Test score saved and retrieved correctly
   - Test 404 for unknown request_id

Show the Alembic upgrade command and how to run integration tests.
```

### Verification Prompt

```text
Verify Sprint 2 acceptance criteria:
1. alembic upgrade head  → applies migration cleanly
2. POST /aml/score → score persisted (verify via psql SELECT)
3. GET /aml/score/{id} → returns same score
4. GET /aml/score/nonexistent-uuid → 404 with error_code=NOT_FOUND
5. Service restart → score still retrievable
6. DB operations add < 10ms: measure using processing_ms field
```

---

## Sprint 3 — ML Risk Model (XGBoost)

### Prompt

```text
Implement Sprint 3 of the AML Passport system (v0.4.0).
Sprints 0–2 are complete. Do NOT break existing endpoints.

Goal: Replace rule-based risk_score with an XGBoost ML model. Rules become features.
      Add Redis for velocity counters. Persist model_version with each score.

Deliver:

1. ml/training/train_xgb.py
   - Generates synthetic dataset: 5000 transactions with labels (fraud=1/0)
   - Features: txn_amount_norm (log1p), velocity_1h, velocity_24h, geo_risk_score,
     round_amount_flag, new_account_flag, high_amount_flag, hour_of_day
   - Train XGBoost with custom objective: weight FN 10x more than FP
   - Save model to ml/models/xgb_v1.pkl, save feature names to ml/models/features_v1.json
   - Print: precision, recall, F1 on test set (must be F1 > 0.82)

2. services/aml-engine/models/xgb_scorer.py
   - XGBoostScorer class:
     - load(model_path, feature_path) — loads pkl + feature names
     - score(features: dict) -> float — returns probability [0,1]
     - hot_reload(): reload model binary if file mtime changed

3. services/aml-engine/models/model_registry.py
   - ModelRegistry singleton: holds current XGBoostScorer
   - register(version, model_path, feature_path)
   - get_current() -> XGBoostScorer

4. services/aml-engine/cache/redis_client.py
   - Async Redis client (aioredis)
   - increment_velocity(sender_id, window_seconds) -> int
   - URL from env: REDIS_URL

5. Update feature_extractor.py
   - Replace in-memory velocity counter with Redis calls
   - Add velocity_24h feature

6. Update routers/score.py
   - Use XGBoostScorer.score() for risk_score
   - Rules still run → flags still returned
   - risk_band derived from ML score: LOW<0.3, MEDIUM<0.6, HIGH>=0.6

7. Update ScoreResponse schema — add:
   - model_version: str (e.g., "xgb-v1.0.0")
   - feature_hash: str (SHA256 of serialized feature dict)

8. Update score_events DB table (new Alembic migration):
   - Add columns: model_version VARCHAR(32), feature_hash VARCHAR(64), gnn_score DECIMAL (nullable)

9. Update docker-compose.yml — add redis:7-alpine service

10. tests/unit/test_xgb_scorer.py
    - Test scorer returns float in [0,1]
    - Test model hot-reload does not crash

Show: python ml/training/train_xgb.py  output (F1 score).
```

### Verification Prompt

```text
Verify Sprint 3 acceptance criteria:
1. python ml/training/train_xgb.py → F1 > 0.82 printed
2. POST /aml/score → response includes model_version and feature_hash
3. High-risk features → risk_score closer to 1.0
4. Redis velocity: same sender_id, 6 rapid calls → velocity_spike flag in response
5. p99 latency < 150ms (measure via 100 sequential curl calls)
```

---

## Sprint 4 — Passport Generation (ECDSA)

### Prompt

```text
Implement Sprint 4 of the AML Passport system (v0.5.0).
Sprints 0–3 are complete. Do NOT break existing endpoints.

Goal: New passport-service that generates a cryptographically signed AML Passport
      based on an existing score event.

Deliver:

1. services/passport-service/ (new service — mirror aml-engine structure)
   main.py, routers/passport.py, schemas/passport_schemas.py,
   models/signer.py, core/key_manager.py, Dockerfile, requirements.txt

2. core/key_manager.py
   - Generates or loads EC P-256 private key from env var SIGNING_KEY_PEM
   - Exposes: get_private_key(), get_public_key_pem()

3. models/signer.py — ECDSASigner class
   - sign(payload: bytes) -> str  (Base64 DER-encoded ECDSA-SHA256 signature)
   - verify(payload: bytes, signature_b64: str) -> bool

4. schemas/passport_schemas.py
   - PassportRequest: score_request_id (UUID)
   - SignatureBlock: value (str), algorithm ("ES256"), key_id (str)
   - PassportResponse: passport_id, issued_at, expires_at (issued_at + 1h),
                       risk_band, signature (SignatureBlock), issuer ("AML-PASSPORT-v1")
   - Passport payload to sign = SHA256(sender_id + risk_band + issued_at.isoformat() + expires_at.isoformat())

5. routers/passport.py
   - POST /aml/passport  (body: PassportRequest)
     → fetch score_event from aml-engine GET /aml/score/{id}
     → sign payload → store in passports table → return PassportResponse
   - GET  /aml/passport/{passport_id}
     → return PassportResponse, 404 if not found, 410 if revoked or expired
   - DELETE /aml/passport/{passport_id}/revoke
     → set revoked_at = now(), revocation_reason from query param

6. DB: shared/schemas/db_models.py — add Passport ORM model
   Columns: passport_id (UUID PK), score_event_id (UUID FK), sender_id,
   risk_band, signature (TEXT), key_id, issued_at, expires_at,
   revoked_at (nullable), revocation_reason (nullable), created_at

7. Alembic migration for passports table in passport-service

8. Add passport-service to docker-compose.yml (port 8001)
   aml-engine URL injected via AML_ENGINE_URL env var

9. tests/integration/test_passport.py
   - POST score → POST passport → GET passport → verify signature
   - DELETE /revoke → GET returns 410
   - Get with expired passport (mock time) → returns 410

Show: end-to-end curl: score → passport → verify signature with openssl.
```

### Verification Prompt

```text
Verify Sprint 4 acceptance criteria:
1. POST /aml/passport with valid score_request_id → 201, returns passport with signature
2. GET /aml/passport/{id} → returns same passport
3. Signature verifiable:
   echo -n "<payload>" | openssl dgst -sha256 -verify public.pem -signature sig.bin
4. DELETE .../revoke → GET returns 410 Gone
5. Score event must exist → POST passport with fake score_request_id → 404
```

---

## Sprint 5 — API Gateway + Auth

### Prompt

```text
Implement Sprint 5 of the AML Passport system (v0.6.0).
Sprints 0–4 are complete.

Goal: Single API gateway with JWT auth and per-bank rate limiting.
      All public traffic must route through gateway only.

Deliver:

1. services/gateway/ (new service)
   main.py, routers/proxy.py, core/auth.py, core/rate_limiter.py,
   schemas/error_schemas.py, Dockerfile, requirements.txt

2. core/auth.py
   - verify_jwt(token: str) -> dict  using python-jose (RS256)
   - Public key loaded from env: JWT_PUBLIC_KEY_PEM
   - Raises 401 HTTPException if invalid/expired
   - Extracts claims: sub (bank_id), exp, iat

3. core/rate_limiter.py
   - Redis-backed sliding window: key = "rl:{bank_id}:{endpoint}"
   - Limits per sprint_plan.md §Rate Limits table
   - Returns 429 with Retry-After header if exceeded

4. schemas/error_schemas.py
   - ErrorResponse: error_code, message, trace_id, retry_after (int | None)

5. routers/proxy.py
   - Depends on verify_jwt and rate_limiter
   - Reverse-proxies to aml-engine (AML_ENGINE_URL) and passport-service (PASSPORT_SERVICE_URL)
   - Injects X-Trace-ID header (UUID generated per request, propagated upstream)
   - Routes:
     POST /aml/score        → aml-engine
     GET  /aml/score/{id}   → aml-engine
     POST /aml/passport     → passport-service
     GET  /aml/passport/{id}         → passport-service
     DELETE /aml/passport/{id}/revoke → passport-service

6. Update docker-compose.yml
   - gateway service on port 8080
   - Remove port exposure from aml-engine and passport-service (internal only)
   - Add JWT_PUBLIC_KEY_PEM, AML_ENGINE_URL, PASSPORT_SERVICE_URL envs

7. tests/integration/test_gateway.py
   - Missing token → 401
   - Expired token → 401 with error_code=TOKEN_EXPIRED
   - Exceed rate limit → 429 with Retry-After
   - Valid token → proxied correctly

Generate a test RS256 keypair and show how to export JWT_PUBLIC_KEY_PEM.
Show: curl with Bearer token through gateway → correct response.
```

### Verification Prompt

```text
Verify Sprint 5 acceptance criteria:
1. curl POST /aml/score without Authorization → 401
2. curl with valid JWT → 200 (proxied to aml-engine)
3. Loop 2600 identical requests → first 2500 succeed, rest return 429
4. X-Trace-ID present in response headers
5. aml-engine and passport-service not reachable directly (no exposed ports)
```

---

## Sprint 6 — Graph-Based Fraud Detection (GNN)

### Prompt

```text
Implement Sprint 6 of the AML Passport system (v0.7.0).
Sprints 0–5 are complete.

Goal: Add asynchronous GNN scoring via Kafka. Synchronous path must NOT be slowed.
      GNN result is written back to the score_events table when ready.

Deliver:

1. services/aml-engine/kafka/producer.py
   - AIOKafkaProducer wrapper
   - publish_score_request(request_id, features_dict) → publishes to aml.score.requests
   - Serializes to JSON

2. services/gnn-worker/ (new service)
   main.py, consumer.py, models/gnn_model.py, Dockerfile, requirements.txt

3. models/gnn_model.py
   - RGCNScorer class using DGL
   - Synthetic pre-trained model: build_synthetic_graph(), train(), save()
   - score_node(sender_hash, receiver_hash, graph) -> float
   - Pseudonymize: SHA256(sender_id)[:16]

4. consumer.py
   - AIOKafkaConsumer on aml.score.requests
   - For each message: extract features, run RGCNScorer, publish result to aml.gnn.results

5. services/aml-engine/kafka/gnn_result_consumer.py
   - AIOKafkaConsumer on aml.gnn.results
   - On result: UPDATE score_events SET gnn_score = ? WHERE request_id = ?
   - Start this consumer as background task in aml-engine lifespan

6. Update ScoreResponse schema:
   - gnn_score: float | None  (None until async result written back)
   - score_mode: Literal["FAST", "DEEP"]  (FAST on initial return, DEEP once GNN ready)

7. Update GET /aml/score/{id}:
   - Returns gnn_score if available in DB, else None
   - Returns score_mode accordingly

8. Add to docker-compose.yml:
   - zookeeper and kafka (confluentinc/cp-kafka:7.5.0)
   - gnn-worker service
   - Kafka env vars: KAFKA_BOOTSTRAP_SERVERS

9. ml/training/train_gnn.py
   - Build synthetic transaction graph (500 nodes, 2000 edges, 5% fraud nodes)
   - Train RGCN for 10 epochs
   - Save to ml/models/gnn_v1.pt

10. tests/integration/test_gnn_pipeline.py
    - POST /aml/score → gnn_score is None initially
    - Wait 6 seconds → GET /aml/score/{id} → gnn_score is populated

Show: docker-compose logs gnn-worker to confirm message processing.
```

### Verification Prompt

```text
Verify Sprint 6 acceptance criteria:
1. POST /aml/score → response.gnn_score is null, score_mode=FAST
2. Wait 5s → GET /aml/score/{id} → gnn_score is a float, score_mode=DEEP
3. Synchronous path latency NOT affected: p99 still < 200ms
4. Kafka topic aml.score.requests has messages: kafka-console-consumer ...
5. Pseudonymized sender IDs in gnn-worker logs (not raw sender_id)
```

---

## Sprint 7 — Federated Learning Coordinator

### Prompt

```text
Implement Sprint 7 of the AML Passport system (v0.8.0).
Sprints 0–6 are complete.

Goal: Federated Learning coordinator allowing banks to push gradient updates
      and pull the aggregated global model, without sharing raw data.

Deliver:

1. services/federated/ (new service)
   main.py, coordinator.py, routers/model.py, routers/health.py,
   schemas/fed_schemas.py, core/aggregation.py, core/dp_noise.py,
   Dockerfile, requirements.txt

2. schemas/fed_schemas.py
   - ModelUpdate: bank_id (str), round_id (int), weights (list[list[float]]),
                  n_samples (int), dp_epsilon_spent (float)
   - GlobalModelResponse: round_id, weights, updated_at

3. core/aggregation.py
   - FedAvgAggregator:
     - add_update(update: ModelUpdate)
     - aggregate() -> list[list[float]]  (weighted FedAvg: nᵢ/N · wᵢ)
     - reset()

4. core/dp_noise.py
   - add_gaussian_noise(weights, sigma=0.01) -> list[list[float]]
   - validate_epsilon_budget(epsilon_spent, max_budget=10.0) -> bool

5. coordinator.py
   - FL round state machine:
     WAITING → COLLECTING (when round starts) → AGGREGATING → DISTRIBUTING → WAITING
   - Minimum 2 bank updates before aggregation triggers
   - Persists global model weights to ml/models/fl_global_vN.pkl (N = round number)

6. routers/model.py
   - POST /fed/model/push  (JWT-authenticated, bank_id from token)
     → validates DP epsilon, adds update, triggers aggregation if threshold met
     → 202 Accepted
   - GET  /fed/model/pull
     → returns current global model weights as GlobalModelResponse
   - GET  /fed/rounds
     → returns: current_round, status, updates_received, updates_needed

7. Add to docker-compose.yml:
   - federated service on port 8003

8. ml/training/fl_client_sim.py
   - Simulates 3 bank clients:
     - Each loads xgb_v1.pkl, trains on local synthetic data (500 samples)
     - Extracts weights as list[list[float]] (use model.get_booster().get_dump() or XGB leaf weights)
     - POSTS to /fed/model/push with unique bank_id JWT
   - After all push → GET /fed/model/pull → print received round_id

9. tests/integration/test_federated.py
   - Simulate 2 pushes → verify aggregate triggers
   - GET /fed/rounds → status transitions correctly
   - DP noise added: weights before and after push differ

Show: python ml/training/fl_client_sim.py output showing successful FL round.
```

### Verification Prompt

```text
Verify Sprint 7 acceptance criteria:
1. python ml/training/fl_client_sim.py → 3 banks push, round completes, model pulled
2. GET /fed/rounds → status=DISTRIBUTING after 2 updates
3. Aggregated weights file appears in ml/models/fl_global_v1.pkl
4. DP epsilon budget tracked: /fed/rounds shows epsilon_spent per round
5. No raw transaction data in push payloads (only weights + metadata)
```

---

## Sprint 8 — ZKP Layer (Groth16)

### Prompt

```text
Implement Sprint 8 of the AML Passport system (v0.9.0).
Sprints 0–7 are complete.

Goal: Upgrade passport-service to generate a Groth16 zero-knowledge proof
      proving risk_score < threshold WITHOUT revealing risk_score.

Deliver:

1. ml/circuits/risk_below_threshold.circom
   - Template RiskBelowThreshold with:
     Private signals: risk_score (integer, scaled 0–1000), feature_hash
     Public signals: threshold (default 300 = 0.30 scaled), transaction_hash
   - Constraints:
     risk_score >= 0, risk_score <= 1000
     risk_score < threshold
     Poseidon hash of [risk_score] === feature_hash (use circomlibjs Poseidon)
   - Compile with circom and generate proving key (powers of tau phase 1 + 2)

2. shared/crypto/zkp_prover.py
   - ZKPProver class:
     - prove(risk_score_int, feature_hash, threshold, transaction_hash) -> ZKProofBlock
       Calls snarkjs groth16 prove via subprocess, returns parsed proof JSON
     - generate_transaction_hash(sender_id, receiver_id, amount, currency) -> str
       SHA256(f"{sender_id}|{receiver_id}|{amount}|{currency}")
     - Scale risk_score: int(risk_score * 1000)

3. shared/crypto/zkp_verifier.py
   - ZKPVerifier class:
     - verify(proof_block: ZKProofBlock) -> bool
       Calls snarkjs groth16 verify via subprocess using verification_key.json

4. schemas/passport_schemas.py — update PassportResponse:
   Add zk_proof: ZKProofBlock

   New schema ZKProofBlock:
   - proof: str (Base64 of proof JSON)
   - public_inputs: list[str]  ([transaction_hash, str(threshold)])
   - circuit_id: str ("risk_below_threshold-v1")
   - circuit_version: str

5. Update passport routers/passport.py:
   POST /aml/passport:
   - After ECDSA signing, call ZKPProver.prove()
   - Store proof in passports table (new column: zkp_proof JSONB)
   - Include zk_proof in PassportResponse

6. New Alembic migration: add zkp_proof JSONB column to passports table

7. Update GET /aml/passport/{id}:
   - Return zk_proof if present (new passports)
   - Return zk_proof: null for legacy passports (backward compat)

8. tests/unit/test_zkp.py
   - Test ZKPProver: valid score (150 < 300) → proof generated
   - Test ZKPProver: invalid score (400 > 300) → raises ValueError
   - Test ZKPVerifier: valid proof → True; tampered proof → False

Pre-requisite: ensure snarkjs and Node.js 18+ are installed in passport-service Dockerfile.
Show: full end-to-end — score → passport with ZK proof → print proof.public_inputs.
```

### Verification Prompt

```text
Verify Sprint 8 acceptance criteria:
1. POST /aml/passport for LOW-risk score → zk_proof present in response
2. ZKPVerifier.verify(proof_block) → True
3. Tamper with proof.proof string → ZKPVerifier.verify → False
4. HIGH-risk score (>0.30) → POST /aml/passport → 422 with "score exceeds ZKP threshold"
5. Proof generation time: measure wall clock < 2s
6. Legacy passport (no ZKP) still retrievable normally
```

---

## Sprint 9 — Foreign Bank Verification

### Prompt

```text
Implement Sprint 9 of the AML Passport system (v1.0.0-rc1).
Sprints 0–8 are complete.

Goal: verify-service allowing foreign banks to validate an AML Passport
      over REST or gRPC without re-running AML.

Deliver:

1. services/verify-service/ (new service)
   main.py, routers/verify.py, grpc/verify.proto, grpc/verify_servicer.py,
   core/signature_verifier.py, core/zkp_verifier.py (reuse shared/crypto),
   schemas/verify_schemas.py, Dockerfile, requirements.txt

2. grpc/verify.proto

   ```proto
   syntax = "proto3";
   service PassportVerifier {
     rpc VerifyPassport (VerifyRequest) returns (VerifyResponse);
   }
   message VerifyRequest { string passport_id = 1; string passport_blob = 2; string verifier_bic = 3; }
   message VerifyResponse { bool valid = 1; string action = 2; string risk_band = 3;
                            string expiry_status = 4; int32 verification_ms = 5; }
   ```

3. schemas/verify_schemas.py
   - VerifyRequest: passport_id (str), passport_blob (str), verifier_bic (str)
   - VerifyResponse: valid (bool), action (APPROVE/REJECT/REVIEW), passport_id,
                     risk_band, verified_at, expiry_status (VALID/EXPIRED/REVOKED),
                     verification_ms (int)

4. Verification logic (shared between REST and gRPC):
   def verify_passport(passport_blob, db_session, zkp_verifier, sig_verifier):
     1. Parse passport blob JSON
     2. Check expires_at > now → EXPIRED
     3. Look up in passports DB → check revoked_at IS NULL → REVOKED
     4. Reconstruct payload → verify ECDSA signature → REJECT if invalid
     5. If zk_proof present → ZKPVerifier.verify() → REJECT if false
     6. Insert into verification_log
     7. Return APPROVE

5. routers/verify.py — POST /aml/verify (REST)

6. grpc/verify_servicer.py — VerifyPassportServicer implementing gRPC

7. DB: add verification_log table (Alembic migration)
   Columns: log_id, passport_id, verifier_bic, result, verified_at, verification_ms

8. Add verify-service to docker-compose.yml (port 8002, gRPC on 50051)

9. tests/integration/test_verify.py
   - Valid passport → APPROVE
   - Expired passport → REJECT / expiry_status=EXPIRED
   - Revoked passport → REJECT / expiry_status=REVOKED
   - Tampered signature → REJECT
   - Invalid ZKP → REJECT
   - All results logged to verification_log

10. scripts/foreign_bank_sim.py
    - Simulates foreign bank:
      Requests score → requests passport → sends PassportResponse to verify-service
    - Prints APPROVE / REJECT result

Show full end-to-end CLI run: python scripts/foreign_bank_sim.py
```

### Verification Prompt

```text
Verify Sprint 9 acceptance criteria:
1. python scripts/foreign_bank_sim.py → prints APPROVE for valid passport
2. REST POST /aml/verify with expired passport → 200 {valid:false, expiry_status:EXPIRED}
3. gRPC call (use grpcurl): VerifyPassport with valid passport → valid=true
4. p99 verification latency < 50ms (100 sequential calls)
5. verification_log entry created for every call: SELECT COUNT(*) FROM verification_log
```

---

## Sprint 10 — Production Hardening

### Prompt

```text
Implement Sprint 10 of the AML Passport system (v1.0.0).
Sprints 0–9 are complete.

Goal: Make the system Kubernetes-ready and production-hardened.

Deliver:

1. infra/k8s/ — Kubernetes manifests for all services
   For each service (gateway, aml-engine, passport-service, verify-service,
   federated, gnn-worker):
   - deployment.yaml (image, resources: cpu/memory requests+limits, liveness/readiness probes)
   - service.yaml (ClusterIP; NodePort for gateway only)
   - hpa.yaml (HPA: aml-engine 3–10 pods on 70% CPU; verify-service 3–8 pods)
   - configmap.yaml (non-secret config)
   - secret.yaml (template only — no real secrets committed)

2. infra/k8s/postgres/
   - StatefulSet for PostgreSQL 16 with PersistentVolumeClaim
   - Headless service for stable DNS

3. infra/k8s/redis/
   - Redis 7 deployment with Cluster mode ConfigMap

4. infra/k8s/kafka/
   - Kafka StatefulSet (3 brokers) + Zookeeper StatefulSet (3 nodes)

5. infra/k8s/istio/
   - PeerAuthentication: STRICT mTLS for all pods in aml-passport namespace
   - DestinationRule per service

6. infra/k8s/monitoring/
   - ServiceMonitor for Prometheus scraping (all /metrics endpoints)
   - PrometheusRule for alerts:
     * aml_score_latency_p99 > 200ms → warning
     * aml_error_rate > 1% → critical
   - Grafana ConfigMap with dashboard JSON (AML Passport Overview)

7. .github/workflows/ci.yml
   - trigger: push + pull_request
   - Jobs: lint (ruff), test (pytest), build (docker build --no-cache),
           security (bandit), contract (schemathesis against OpenAPI spec)
   - On merge to main: push images to registry

8. .github/workflows/deploy.yml
   - trigger: push to main
   - Uses ArgoCD CLI to sync aml-passport application in staging

9. tests/load/score_load.js (k6 script)
   - 100 concurrent VUs, 2 minutes
   - POST /aml/score with random payloads
   - Assert: p99 < 200ms, error rate < 0.1%

10. docs/runbook.md
    - How to: deploy, rollback, rotate signing keys, check Kafka lag,
      run FL round manually, revoke a passport, check Grafana dashboards

Show: kubectl apply -k infra/k8s/ to deploy all manifests.
Show: k6 run tests/load/score_load.js expected output format.
```

### Verification Prompt

```text
Final v1.0.0 Gate — Verify all acceptance criteria:
1. kubectl get pods -n aml-passport → all Running, no CrashLoopBackOff
2. k6 run tests/load/score_load.js → p99 < 200ms, error_rate < 0.1%
3. Kill aml-engine pod → auto-restarted within 30s by HPA
4. python ml/training/fl_client_sim.py → FL round completes
5. python scripts/foreign_bank_sim.py → APPROVE printed
6. Grafana dashboard shows green: latency, error_rate, throughput
7. bandit + ruff pass with 0 high-severity issues
```

---

## Cross-Sprint Conventions

### Commit Message Template

```text
feat(sprint-N): <short description>

- <change 1>
- <change 2>

Refs: sprint_plan.md Sprint N
```

### PR Checklist Template

```markdown
## Sprint N - PR Checklist
- [ ] All acceptance criteria from sprint_plan.md met
- [ ] No existing endpoints broken (regression test passed)
- [ ] New endpoints documented in contracts/openapi.yaml
- [ ] structlog JSON logs present for all new code paths
- [ ] Unit + integration tests added
- [ ] docker-compose up works end-to-end
```

---

Generated from docs/prd.md and docs/sprint_plan.md — AML Passport v1.0.0
