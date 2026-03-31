<!-- markdownlint-disable MD024 MD033 -->
# AML Passport — Sprint-Based Engineering Execution Plan

> **Role**: Senior Fintech Systems Architect & ML Engineer
> **Document Version**: 1.0.0 | **Date**: 2025-Q3
> **System**: India-Origin Cross-Border AML Passport

---

## 0. Engineering Philosophy

```text
f(x) = dummy_AML → rule_scoring → ML_model → GNN → Federated + ZKP → Verified Passport
```

**Guiding Principles:**

- Every sprint produces a **deployable, testable system**
- One major feature per sprint (no big-bang releases)
- Modular boundaries enforced from Day 0
- Contracts (API schemas, data models) are first-class citizens
- Observability baked in from Sprint 0

---

## 1. Repository & Engineering Standards

### 1.1 Monorepo Structure

```text
aml-passport/
├── services/
│   ├── aml-engine/          # ML scoring service (FastAPI)
│   ├── passport-service/    # ZKP + signature (FastAPI)
│   ├── verify-service/      # Foreign bank verify (FastAPI + gRPC)
│   ├── federated/           # Flower FL coordinator (FastAPI)
│   └── gateway/             # API Gateway (FastAPI)
├── shared/
│   ├── schemas/             # Pydantic models (shared across services)
│   ├── crypto/              # ZKP + ECDSA utilities
│   └── utils/               # Logging, tracing helpers
├── infra/
│   ├── k8s/                 # Kubernetes manifests
│   ├── terraform/           # Cloud IaC
│   └── docker/              # Dockerfiles
├── ml/
│   ├── training/            # Offline training pipelines
│   ├── evaluation/          # Model eval + drift detection
│   └── circuits/            # ZKP circuit definitions
├── tests/
│   ├── unit/
│   ├── integration/
│   └── load/
├── contracts/               # OpenAPI + Protobuf definitions
└── docs/
    ├── prd.md
    └── sprint_plan.md
```

### 1.2 Git Workflow

```text
main           ← production-stable (protected)
  └── develop  ← integration branch
        ├── feature/sprint-1-rule-engine
        ├── feature/sprint-2-persistence
        └── hotfix/xxx
```

- **Branch naming**: `feature/sprint-{N}-{slug}`, `fix/{slug}`, `hotfix/{slug}`
- **PR rule**: All PRs require 1 reviewer + CI pass
- **Versioning**: Semantic Versioning (`MAJOR.MINOR.PATCH`)
  - Sprint 0 = `v0.1.0`, Sprint 1 = `v0.2.0`, etc.
- **Commit standard**: Conventional Commits (`feat:`, `fix:`, `chore:`, `test:`)

### 1.3 Testing Strategy

| Level | Tool | Coverage Target | When |
| ----- | ---- | --------------- | ---- |
| Unit | `pytest` | > 80% | Every PR |
| Integration | `pytest + httpx` | All API paths | Every sprint |
| Contract | `schemathesis` | 100% endpoints | Every sprint |
| Load | `k6` | 1M txn/day | Sprint 5+ |
| Security | `bandit + OWASP ZAP` | OWASP Top 10 | Sprint 4+ |
| ML Model | Custom eval pipeline | F1 > 0.92 | Sprint 3+ |

### 1.4 Observability Stack (from Sprint 0)

```text
Service → OpenTelemetry SDK → Collector → Prometheus → Grafana
                           └──────────→ Jaeger (trace)
```

- **Structured logging**: `structlog` (JSON output)
- **Metrics**: Request count, latency P50/P95/P99, error rate
- **Tracing**: Distributed trace ID propagated via `X-Trace-ID` header

---

## 2. Phase Overview

```text
Phase 1 (Sprint 0-1): Skeleton + Rule Engine
Phase 2 (Sprint 2-3): Persistence + ML Model
Phase 3 (Sprint 4-5): Passport + Signature
Phase 4 (Sprint 6-7): Graph + Federated Learning
Phase 5 (Sprint 8-9): ZKP + Foreign Verification
Phase 6 (Sprint 10):  Production Hardening
```

---

## Sprint 0 — Runnable Skeleton (v0.1.0)

**Duration**: 1 week | **Team**: 1–2 engineers

### Objective

Build the minimal end-to-end working system: a FastAPI service that accepts a transaction, runs a dummy AML score, and returns a structured response.

### Architecture

```text
Client
  │
  ▼
┌─────────────────────────────┐
│  aml-engine (FastAPI)       │
│  POST /aml/score            │
│  → dummy_scorer(x) → score  │
└─────────────────────────────┘
```

### Features Added

- FastAPI service with health endpoint
- `POST /aml/score` — dummy AML scorer
- Structured Pydantic request/response models
- Docker Compose setup for local dev
- Structured JSON logging via `structlog`
- OpenTelemetry basic tracing setup

### Folder Structure

```text
services/aml-engine/
├── main.py               # FastAPI app entrypoint
├── routers/
│   └── score.py          # /aml/score endpoint
├── models/
│   └── scorer.py         # Dummy scorer logic
├── schemas/
│   └── score_schemas.py  # Request/Response Pydantic models
├── core/
│   ├── logging.py        # structlog setup
│   └── tracing.py        # OpenTelemetry setup
├── Dockerfile
└── requirements.txt
```

### API Shape

```python
# POST /aml/score
class ScoreRequest(BaseModel):
    sender_id: str
    receiver_id: str
    amount: float
    currency: str
    destination: str

class ScoreResponse(BaseModel):
    request_id: str       # UUID
    risk_score: float     # 0.0 – 1.0
    risk_band: str        # LOW | MEDIUM | HIGH
    recommended_action: str  # APPROVE | REVIEW | REJECT
    processing_ms: int
```

### Dummy Scorer Logic

```python
def dummy_score(request: ScoreRequest) -> float:
    """Placeholder: always returns 0.05 (LOW risk)."""
    return 0.05
```

### Data Models

No database in Sprint 0. All state is ephemeral.

### Deliverables

- [ ] `docker-compose up` starts the service
- [ ] `POST /aml/score` returns a valid JSON response
- [ ] `/health` returns `{"status": "ok"}`
- [ ] Pytest unit test for scorer

### Acceptance Criteria

- `curl -X POST /aml/score` returns HTTP 200 with `risk_score`, `risk_band`
- `pytest tests/unit/` passes with > 0 tests
- All logs are structured JSON

---

## Sprint 1 — Rule-Based Scorer (v0.2.0)

**Duration**: 1 week | **Team**: 2 engineers

### Objective

Replace the dummy scorer with a deterministic, rule-based AML engine. This is the **fast-path synchronous scoring** that satisfies the < 200ms SLA.

### Architecture

```text
Client
  │
  ▼
┌────────────────────────────────────────┐
│  aml-engine (FastAPI)                  │
│  POST /aml/score                       │
│  → RuleEngine.evaluate(features) →     │
│    [round_amount, velocity, geo_risk]  │
└────────────────────────────────────────┘
```

### Features Added

- Rule engine with configurable thresholds
- Feature extraction pipeline
  - `round_amount_flag` — amount divisible by round numbers
  - `new_account_flag` — account age < 30 days (mocked)
  - `geo_risk_score` — FATF country risk table (static dict)
  - `velocity_spike_flag` — > N transactions per hour (in-memory counter)
- Confidence score added to response
- Rule registry (YAML-driven, hot-reloadable)

### Schema Changes

```python
class ScoreResponse(BaseModel):
    request_id: str
    risk_score: float
    risk_band: Literal["LOW", "MEDIUM", "HIGH"]
    confidence: float        # NEW
    flags: list[RuleFlag]    # NEW — list of triggered rules
    recommended_action: str
    processing_ms: int

class RuleFlag(BaseModel):
    rule_id: str
    severity: Literal["INFO", "WARN", "CRITICAL"]
    description: str
```

### Rule Configuration (YAML)

```yaml
# config/rules.yaml
rules:
  round_amount:
    threshold: 1000
    severity: WARN
  geo_risk:
    high_risk_countries: [IR, KP, SY, MM]
    severity: CRITICAL
  velocity:
    max_txn_per_hour: 5
    severity: WARN
```

### System Changes

- `RuleEngine` class with pluggable rule functions
- `FeatureExtractor` that derives rule features from `ScoreRequest`
- In-memory velocity counter (dict with TTL)

### Deliverables

- [ ] Rule engine with ≥ 5 rules
- [ ] YAML-driven rule config
- [ ] `flags` array in response with triggered rules
- [ ] Integration test for each rule

### Acceptance Criteria

- Transactions to high-risk countries return `risk_band = HIGH`
- Round-number transactions > threshold trigger `round_amount` flag
- All rules independently testable via unit tests
- p99 latency < 50ms (synchronous rule eval)

---

## Sprint 2 — Persistence Layer (v0.3.0)

**Duration**: 1 week | **Team**: 2 engineers

### Objective

Add PostgreSQL persistence for scoring events. This enables audit trails, replay, and future ML training data.

### Architecture

```text
Client → POST /aml/score
           │
           ▼
       aml-engine
           │
     ┌─────┴─────┐
     │           │
  RuleEngine  PostgreSQL
                 │
           score_events table
```

### Features Added

- PostgreSQL integration via `SQLAlchemy 2.0` (async)
- `score_events` table with full audit log
- `GET /aml/score/{request_id}` — retrieve past score
- Database migration tooling via `Alembic`
- Connection pooling via `asyncpg`

### Data Model

```sql
CREATE TABLE score_events (
    request_id      UUID PRIMARY KEY,
    sender_id       VARCHAR(64) NOT NULL,
    receiver_id     VARCHAR(64) NOT NULL,
    amount          DECIMAL(18, 4) NOT NULL,
    currency        CHAR(3) NOT NULL,
    destination     VARCHAR(64) NOT NULL,
    risk_score      DECIMAL(5, 4) NOT NULL,
    risk_band       VARCHAR(10) NOT NULL,
    flags           JSONB,
    recommended_action VARCHAR(20) NOT NULL,
    processing_ms   INTEGER,
    created_at      TIMESTAMPTZ DEFAULT NOW()
);
CREATE INDEX idx_score_events_sender ON score_events(sender_id);
```

### New Endpoint

```text
GET /aml/score/{request_id}
→ Returns previously computed ScoreResponse (from DB)
```

### Docker Compose Addition

```yaml
services:
  postgres:
    image: postgres:16
    environment:
      POSTGRES_DB: aml_passport
      POSTGRES_USER: aml
      POSTGRES_PASSWORD: secret
    ports: ["5432:5432"]
```

### Deliverables

- [ ] Score events persisted to PostgreSQL on every request
- [ ] `GET /aml/score/{id}` retrieves historical score
- [ ] Alembic migration for `score_events` table
- [ ] Async DB tests using `pytest-asyncio`

### Acceptance Criteria

- Score event survives service restart
- `GET /aml/score/{id}` returns HTTP 404 for unknown IDs
- DB operations add < 10ms to total latency

---

## Sprint 3 — ML Risk Model (v0.4.0)

**Duration**: 2 weeks | **Team**: 2–3 engineers (1 ML, 1–2 backend)

### Objective

Replace the rule-based score with a real ML model (gradient boosted trees). Rules become features for the model.

### Architecture

```text
Client → POST /aml/score
              │
         aml-engine
              │
     ┌────────┴───────────┐
     │                    │
 FeatureExtractor      ModelRegistry
     │                    │
 rule_features +       XGBoost model
 velocity_features         │
              └────────────┘
                   │
              risk_score (ML)
                   │
              PostgreSQL
```

### Features Added

- `XGBoostScorer` using tabular features
- `FeatureExtractor` — constructs feature vector from request + rule flags
- Model binary versioning + model registry (file-based, S3-ready)
- Velocity counters migrated to Redis (replacing in-memory)
- Async inference path (synchronous XGBoost, async Redis reads)
- Model version logged with each scoring event

### Feature Vector (v1)

```python
features = [
    txn_amount_norm,      # log1p(amount)
    velocity_1h,          # Redis counter
    velocity_24h,         # Redis counter
    geo_risk_score,       # FATF lookup
    round_amount_flag,    # bool
    new_account_flag,     # bool
    purpose_mismatch_flag,# bool
    hour_of_day,          # int 0–23
]
```

### Loss Function

```text
L = α·FP_rate + β·FN_rate + γ·Latency_penalty
α=1.0, β=10.0, γ=0.1
```

### Schema Changes

```python
class ScoreResponse(BaseModel):
    ...
    model_version: str    # NEW — e.g., "xgb-v1.0.0"
    feature_hash: str     # NEW — SHA256 of input features
```

### Docker Compose Addition

```yaml
services:
  redis:
    image: redis:7-alpine
    ports: ["6379:6379"]
```

### ML / Training

- Offline training on synthetic dataset (5K transactions)
- Train/val/test split: 70/15/15
- Baseline: precision > 0.85, recall > 0.80, F1 > 0.82
- Model artifact stored in `ml/models/xgb_v1.pkl`

### Deliverables

- [ ] XGBoost model trained and serialized
- [ ] Redis velocity counters integrated
- [ ] `model_version` in every response
- [ ] Offline eval script: `ml/evaluation/eval.py`
- [ ] Model performance report in `ml/evaluation/reports/`

### Acceptance Criteria

- ML model F1 > 0.82 on held-out test set
- p99 latency < 150ms (including Redis round-trip)
- Old rule-based flags still returned alongside ML score
- Model swap (reload) without service restart

---

## Sprint 4 — Passport Generation (v0.5.0)

**Duration**: 2 weeks | **Team**: 3 engineers

### Objective

Introduce the `passport-service`: takes a validated AML score and generates a cryptographically signed passport (no ZKP yet — that's Sprint 8).

### Architecture

```text
Client → POST /aml/passport
              │
         gateway (FastAPI)
              │
     ┌────────┴──────────────────┐
     │                           │
 aml-engine               passport-service
  (fetch score)            (sign + store)
                                 │
                           passports table (PostgreSQL)
```

### New Service: `passport-service`

```text
services/passport-service/
├── main.py
├── routers/
│   └── passport.py
├── models/
│   └── signer.py        # ECDSA signing
├── schemas/
│   └── passport_schemas.py
├── core/
│   └── key_manager.py   # Vault-backed (mocked in dev)
├── Dockerfile
└── requirements.txt
```

### New Endpoints

```text
POST /aml/passport        → Generate passport from score_request_id
GET  /aml/passport/{id}   → Retrieve passport blob
DELETE /aml/passport/{id}/revoke → Revoke passport
```

### Passport Schema

```python
class PassportResponse(BaseModel):
    passport_id: str           # UUID
    issued_at: datetime
    expires_at: datetime       # issued_at + 1 hour
    risk_band: str
    signature: SignatureBlock
    issuer: str                # "AML-PASSPORT-v1"

class SignatureBlock(BaseModel):
    value: str                 # Base64 ECDSA signature
    algorithm: str             # "ES256"
    key_id: str                # Key fingerprint
```

### Data Model

```sql
CREATE TABLE passports (
    passport_id     UUID PRIMARY KEY,
    score_event_id  UUID REFERENCES score_events(request_id),
    sender_id       VARCHAR(64) NOT NULL,
    risk_band       VARCHAR(10) NOT NULL,
    signature       TEXT NOT NULL,
    key_id          VARCHAR(64) NOT NULL,
    issued_at       TIMESTAMPTZ NOT NULL,
    expires_at      TIMESTAMPTZ NOT NULL,
    revoked_at      TIMESTAMPTZ,
    revocation_reason VARCHAR(255),
    created_at      TIMESTAMPTZ DEFAULT NOW()
);
```

### Signing Implementation

```python
from cryptography.hazmat.primitives.asymmetric import ec
from cryptography.hazmat.primitives import hashes, serialization

class ECDSASigner:
    def sign(self, payload: bytes) -> str:
        signature = self.private_key.sign(payload, ec.ECDSA(hashes.SHA256()))
        return base64.b64encode(signature).decode()
```

### Security Notes

- Private key loaded from environment (dev) / HashiCorp Vault (prod)
- `risk_score` is NOT included in the passport blob (only `risk_band`)
- Passport payload = `hash(sender_id + receiver_bic + risk_band + issued_at + expires_at)`

### Deliverables

- [ ] `passport-service` FastAPI service running
- [ ] ECDSA signing working end-to-end
- [ ] Passport TTL enforcement (1 hour expiry)
- [ ] Revocation endpoint
- [ ] Inter-service communication via HTTP (aml-engine ↔ passport-service)

### Acceptance Criteria

- Passport is created only if AML score exists
- Expired passports are rejected on retrieval
- Revoked passports return `410 Gone`
- Signature verifiable with corresponding public key

---

## Sprint 5 — API Gateway + Auth (v0.6.0)

**Duration**: 1 week | **Team**: 2 engineers

### Objective

Add a unified API gateway with JWT authentication, rate limiting, and request routing.

### Architecture

```text
Client
  │
  ▼
┌─────────────────────────────────────────────┐
│  gateway (FastAPI)                          │
│  - JWT validation (python-jose)             │
│  - Rate limiting (slowapi / redis)          │
│  - Routing → aml-engine / passport-service  │
└─────────────────────────────────────────────┘
  │                          │
aml-engine             passport-service
```

### Features Added

- `gateway` service as single entry point
- JWT Bearer token validation (`python-jose`)
- Per-bank rate limiting via Redis (`slowapi`)
- Request ID injection and propagation
- Centralized error handling and error schema

### Rate Limits

| Endpoint | Limit |
| -------- | ----- |
| `POST /aml/score` | 2,500 req/min |
| `POST /aml/passport` | 2,500 req/min |
| `POST /aml/verify` | 5,000 req/min |
| `DELETE /aml/passport/:id/revoke` | 10 req/min |

### Error Response Schema

```python
class ErrorResponse(BaseModel):
    error_code: str       # e.g., "RATE_LIMITED"
    message: str
    trace_id: str         # for support correlation
    retry_after: int | None
```

### Deliverables

- [ ] All traffic routes through gateway
- [ ] Unauthenticated requests return `401`
- [ ] Rate-limited requests return `429` with `Retry-After`
- [ ] Trace ID propagated through all services

### Acceptance Criteria

- JWT signed with RS256; public key loaded from config
- Rate limits enforced per `bank_id` claim in JWT
- E2E test: Client → Gateway → aml-engine → passport-service

---

## Sprint 6 — Graph-Based Fraud Detection (v0.7.0)

**Duration**: 2 weeks | **Team**: 2 engineers (1 ML, 1 backend)

### Objective

Introduce GNN-based transaction network analysis as an **asynchronous deep path** scoring layer (no SLA constraint).

### Architecture

```text
POST /aml/score
     │
     ├─ [Synchronous] RuleEngine + XGBoost → fast score (< 200ms)
     │
     └─ [Async via Kafka] GNN Scorer
              │
         aml-engine (Kafka consumer)
              │
         DGL GNN Model (RGCN)
              │
         Updates score_events with gnn_score
              │
         Kafka topic: aml.gnn.results
```

### Kafka Topics Introduced

| Topic | Producer | Consumer |
| ----- | -------- | -------- |
| `aml.score.requests` | aml-engine | gnn-worker |
| `aml.gnn.results` | gnn-worker | aml-engine |
| `aml.score.events` | aml-engine | analytics |

### GNN Model

- Architecture: **Relational Graph Convolutional Network (RGCN)**
- Input: Pseudonymized edge list `(hash(sender), hash(receiver), amount_bucket, timestamp)`
- Output: Node-level fraud probability
- Library: **DGL (Deep Graph Library)**

### Feature Additions

```python
# Added to feature vector (Sprint 3 feature set extended)
gnn_sender_fraud_score: float   # GNN node-level score
gnn_shared_neighbor_ratio: float  # 2-hop neighborhood overlap
gnn_network_centrality: float   # degree centrality
```

### Schema Changes

```python
class ScoreResponse(BaseModel):
    ...
    gnn_score: float | None      # NEW — None until async result arrives
    score_mode: Literal["FAST", "DEEP"]  # NEW
```

### Docker Compose Addition

```yaml
services:
  kafka:
    image: confluentinc/cp-kafka:7.5.0
    environment:
      KAFKA_ADVERTISED_LISTENERS: PLAINTEXT://kafka:9092
  zookeeper:
    image: confluentinc/cp-zookeeper:7.5.0
```

### Deliverables

- [ ] Kafka producer in `aml-engine`
- [ ] GNN worker consumer service
- [ ] DGL RGCN model trained on synthetic graph
- [ ] `gnn_score` written back to `score_events`
- [ ] `GET /aml/score/{id}` returns updated `gnn_score` once available

### Acceptance Criteria

- Synchronous path still returns < 200ms (GNN is non-blocking)
- GNN score available within 5 seconds of scoring request
- Graph edge list contains only pseudonymized IDs

---

## Sprint 7 — Federated Learning Coordinator (v0.8.0)

**Duration**: 2 weeks | **Team**: 2 engineers (1 ML, 1 backend)

### Objective

Add a federated learning coordinator allowing participating banks to train the AML model locally and contribute gradient updates — without sharing raw transaction data.

### Architecture

```text
┌───────────────────────────────────────────────────────┐
│              federated-coordinator (Flower server)     │
│              POST /fed/model/push  (receive updates)  │
│              GET  /fed/model/pull  (distribute model) │
└───────────────────────────────────────────────────────┘
        ↑ FedAvg aggregation         ↑ Differential privacy
        │                            │ (DP noise added before upload)
  Bank A client             Bank B client
  (local train)             (local train)
```

### FL Protocol

```python
# Each bank round:
θᵢ_new = θᵢ_old - η · ∇Lᵢ(θᵢ)          # Local gradient step
θᵢ_upload = θᵢ_new + N(0, σ²·I)          # Add DP noise
# Coordinator:
θ_global = Σᵢ (nᵢ / N) · θᵢ_upload      # FedAvg aggregation
```

### New Service: `federated-coordinator`

```text
services/federated/
├── main.py
├── coordinator.py       # Flower ServerStrategy (FedAvg + SecAgg)
├── routers/
│   ├── model.py         # /fed/model/push, /fed/model/pull
│   └── health.py
├── schemas/
│   └── fed_schemas.py
├── core/
│   ├── aggregation.py   # FedAvg implementation
│   └── dp_noise.py      # Differential privacy noise injection
├── Dockerfile
└── requirements.txt
```

### Endpoints

```text
POST /fed/model/push   → Bank submits gradient update (mTLS authenticated)
GET  /fed/model/pull   → Bank downloads latest global model
GET  /fed/rounds       → Current FL round status
```

### Federated Scope (GNN excluded)

| Component | Federated? | Reason |
| --------- | ---------- | ------ |
| XGBoost / Transformer | ✅ Yes | Each bank trains locally |
| GNN | ❌ No | Requires central edge list for graph topology |
| Rule Engine | ❌ No | Static rules, centrally managed |

### Deliverables

- [ ] Flower coordinator service running
- [ ] `/fed/model/push` endpoint with mTLS (dev: self-signed cert)
- [ ] FedAvg aggregation logic
- [ ] DP noise injection before model upload
- [ ] Bank client simulation script in `ml/training/fl_client_sim.py`

### Acceptance Criteria

- 2+ simulated bank clients can push updates
- Global model updates within 1 FL round (< 30s for simulation)
- DP epsilon budget tracked per round
- No raw transaction data leaves the client

---

## Sprint 8 — ZKP Layer (v0.9.0)

**Duration**: 3 weeks | **Team**: 2–3 engineers (1 crypto, 1–2 backend)

### Objective

Upgrade `passport-service` to generate a zero-knowledge proof that AML risk is below threshold, without revealing the actual score. This is the cryptographic core of the system.

### ZKP Architecture

```text
passport-service
     │
     └── ZKPProver (snarkjs via subprocess / py-snarkjs)
              │
         Circuit: risk_below_threshold.circom
              │
         Public inputs:
           - transaction_hash = H(sender‖receiver‖amount‖currency)
           - threshold = 0.30
         Private inputs:
           - risk_score (NOT revealed)
           - feature_hash = H(raw_features)
         Constraints proven:
           - risk_score < threshold
           - H(raw_features) == feature_hash
           - H(sender‖receiver‖amount‖currency) == transaction_hash
```

### ZKP Circuit (Groth16)

```circom
// circuits/risk_below_threshold.circom
pragma circom 2.0.0;
template RiskBelowThreshold() {
    signal private input risk_score;
    signal private input feature_hash;
    signal public input threshold;
    signal public input transaction_hash;
    // Constraint 1: score is valid range
    assert(risk_score >= 0 && risk_score <= 1000);
    // Constraint 2: score is below threshold
    assert(risk_score < threshold);
    // Constraint 3: feature integrity
    signal computed_hash <== Poseidon([risk_score, ...]);
    assert(computed_hash == feature_hash);
}
```

### Schema Changes

```python
class PassportResponse(BaseModel):
    ...
    zk_proof: ZKProofBlock    # NEW

class ZKProofBlock(BaseModel):
    proof: str                # Base64 Groth16 proof
    public_inputs: list[str]  # [transaction_hash, threshold]
    circuit_id: str           # "risk_below_threshold-v1"
    circuit_version: str      # Semver of circuit
```

### Security Properties

- `risk_score` is a **private input** — never included in any response
- `transaction_hash` binds proof to specific transaction (prevents replay)
- `circuit_version` enables proof migration on circuit upgrades

### Deliverables

- [ ] Groth16 circuit compiled and proving key generated
- [ ] `ZKPProver` class in `shared/crypto/zkp_prover.py`
- [ ] ZK proof included in every new passport
- [ ] Proof generation time < 2s (p99 target)

### Acceptance Criteria

- Verifiable proof generated for every passport
- Invalid score (> threshold) rejected at proof generation
- Proof verification is idempotent and deterministic
- Old passports (no ZKP) remain valid via legacy path

---

## Sprint 9 — Foreign Bank Verification (v1.0.0-rc1)

**Duration**: 2 weeks | **Team**: 3 engineers

### Objective

Build the `verify-service` that allows foreign banks to verify an AML Passport over gRPC or REST, without re-running AML.

### Architecture

```text
Foreign Bank
     │
     └── POST /aml/verify (REST) or VerifyPassport RPC (gRPC)
                  │
           verify-service (FastAPI + grpcio)
                  │
           ┌──────┴──────┐
           │             │
       Signature      ZKP Verifier
       Verifier       (snarkjs verify)
           │
       passports DB
           │
      verification_log
```

### New Service: `verify-service`

```text
services/verify-service/
├── main.py
├── routers/
│   └── verify.py         # REST endpoint
├── grpc/
│   ├── verify.proto      # Protobuf definition
│   └── verify_servicer.py
├── core/
│   ├── signature_verifier.py
│   └── zkp_verifier.py
├── schemas/
│   └── verify_schemas.py
├── Dockerfile
└── requirements.txt
```

### Endpoints

```text
POST /aml/verify   (REST — for HTTP clients)
VerifyPassport RPC (gRPC — for high-throughput bank integrations)
```

### Request / Response

```python
class VerifyRequest(BaseModel):
    passport_id: str
    passport_blob: str     # Full passport JSON
    verifier_bic: str      # Foreign bank BIC

class VerifyResponse(BaseModel):
    valid: bool
    action: Literal["APPROVE", "REJECT", "REVIEW"]
    passport_id: str
    risk_band: str
    verified_at: datetime
    expiry_status: Literal["VALID", "EXPIRED", "REVOKED"]
    verification_ms: int
```

### Verification Logic

```text
1. Decode passport_blob
2. Check expiry (expires_at > now)
3. Check revocation (revoked_at IS NULL)
4. Verify ECDSA signature against issuer public key
5. Verify ZKP using snarkjs (public inputs only)
6. Log verification event to verification_log table
7. Return APPROVE / REJECT
```

### Data Model

```sql
CREATE TABLE verification_log (
    log_id          UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    passport_id     UUID NOT NULL,
    verifier_bic    CHAR(11) NOT NULL,
    result          VARCHAR(10) NOT NULL,
    verified_at     TIMESTAMPTZ DEFAULT NOW(),
    verification_ms INTEGER
);
```

### Deliverables

- [ ] `verify-service` running REST + gRPC
- [ ] ECDSA signature verification
- [ ] ZKP proof verification
- [ ] `verification_log` persisted
- [ ] Foreign bank mTLS client simulation script

### Acceptance Criteria

- Valid passport → `valid: true`, `action: APPROVE`
- Expired passport → `valid: false`, `expiry_status: EXPIRED`
- Tampered signature → `valid: false`, `action: REJECT`
- Verification latency p99 < 50ms
- Concurrent verification of 100 passports in < 5s

---

## Sprint 10 — Production Hardening (v1.0.0)

**Duration**: 2 weeks | **Team**: All engineers

### Objective

Make the system production-ready: Kubernetes deployment, full observability, chaos testing, security hardening.

### Infrastructure

```text
┌────────────────────────────────────────────────────────┐
│                  Kubernetes Cluster (Multi-AZ)         │
│  ┌─────────────┐  ┌──────────────┐  ┌──────────────┐ │
│  │  gateway    │  │  aml-engine  │  │  passport-   │ │
│  │  (3 pods)   │  │  (5 pods)    │  │  service(3p) │ │
│  └─────────────┘  └──────────────┘  └──────────────┘ │
│  ┌─────────────┐  ┌──────────────┐  ┌──────────────┐ │
│  │  verify-svc │  │  federated   │  │  kafka       │ │
│  │  (3 pods)   │  │  (2 pods)    │  │  (3 brokers) │ │
│  └─────────────┘  └──────────────┘  └──────────────┘ │
│  ┌──────────────────────────────────────────────────┐  │
│  │  PostgreSQL 16 (Primary + 2 Read Replicas)       │  │
│  │  Redis 7 (Cluster mode, 3 shards)                │  │
│  └──────────────────────────────────────────────────┘  │
└────────────────────────────────────────────────────────┘
```

### Features Added

- Kubernetes manifests for all services
- HPA (Horizontal Pod Autoscaler) for `aml-engine` and `verify-service`
- Vault Agent Sidecar for HSM session key injection
- Istio service mesh (mTLS between all services)
- Full Prometheus + Grafana dashboards
- Chaos Engineering suite (`chaos-toolkit` or `Chaos Monkey`)
- GitHub Actions CI/CD pipeline → ArgoCD GitOps

### CI/CD Pipeline

```yaml
# .github/workflows/ci.yml
on: [push, pull_request]
jobs:
  test:
    - pytest (unit + integration)
    - schemathesis (contract)
    - bandit (security)
  build:
    - docker build + push to registry
  deploy-staging:
    - argocd sync (staging)
  load-test: # on main only
    - k6 run tests/load/
```

### Acceptance Criteria — v1.0.0 Gate

- [ ] p99 AML scoring latency < 200ms under 2,500 req/min
- [ ] p99 passport generation latency < 2s
- [ ] p99 verification latency < 50ms
- [ ] System availability > 99.95% (30-day measurement)
- [ ] All OWASP Top 10 vulnerabilities addressed
- [ ] Chaos test: service recovers within 30s of pod failure
- [ ] FL round completes with 3 simulated bank clients
- [ ] Full ZKP passport verified by foreign bank client

---

## 3. Complexity Analysis

### 3.1 Latency Budget

| Path | P50 | P99 | Budget |
| ---- | --- | --- | ------ |
| Rule scoring only | 10ms | 30ms | ✅ |
| ML scoring (XGBoost + Redis) | 40ms | 120ms | ✅ |
| Passport generation (ECDSA) | 50ms | 300ms | ✅ |
| Passport verification (ZKP + ECDSA) | 30ms | 50ms | ✅ |
| GNN scoring (async) | 2,000ms | 5,000ms | ✅ (non-blocking) |
| ZKP proof generation (Groth16) | 800ms | 2,000ms | ✅ |

### 3.2 Throughput Targets

| Metric | Target | Bottleneck |
| ------ | ------ | ---------- |
| AML scoring throughput | 2,500 req/min | XGBoost inference (CPU) |
| Passport generation | 2,500 req/min | ECDSA signing |
| Verification | 5,000 req/min | DB read + ZKP verify |
| Kafka throughput | 1M events/day | Kafka broker |

### 3.3 Scaling Levers

| Component | Scaling Strategy |
| --------- | ---------------- |
| `aml-engine` | HPA on CPU (XGBoost) + GPU for PyTorch (future) |
| `passport-service` | HPA on request rate |
| `verify-service` | HPA + read replicas for DB |
| Redis | Cluster mode (horizontal sharding) |
| Kafka | Partition scaling (1 partition = 1 worker) |
| PostgreSQL | Read replicas for `GET` paths |

### 3.4 Known Bottlenecks

1. **ZKP Proof Generation** — Groth16 is CPU-intensive (~800ms). Mitigation: proof generation worker pool, future migration to PLONK for faster proving.
2. **GNN Inference** — Full graph traversal grows with edges. Mitigation: neighbor sampling (GraphSAGE) + incremental graph updates.
3. **FL Aggregation** — Bandwidth grows with model size. Mitigation: gradient compression (TopK sparsification).

---

## 4. Sprint Dependency Map

```text
Sprint 0 (Skeleton)
    │
    ▼
Sprint 1 (Rule Engine)
    │
    ▼
Sprint 2 (Persistence) ──┐
    │                     │
    ▼                     │
Sprint 3 (ML Model)      │
    │                     │
    ▼                     │
Sprint 4 (Passport) ◄────┘
    │
    ▼
Sprint 5 (Gateway + Auth)
    │
    ├─────────────────────┐
    ▼                     ▼
Sprint 6 (GNN)      Sprint 7 (Federated)
    │                     │
    └──────────┬──────────┘
               ▼
          Sprint 8 (ZKP)
               │
               ▼
          Sprint 9 (Foreign Verify)
               │
               ▼
          Sprint 10 (Production)
```

---

## 5. Summary Table

| Sprint | Version | Feature | Duration | Deployable? |
| ------ | ------- | ------- | -------- | ----------- |
| 0 | v0.1.0 | Runnable skeleton + dummy scorer | 1 wk | ✅ |
| 1 | v0.2.0 | Rule-based AML engine | 1 wk | ✅ |
| 2 | v0.3.0 | PostgreSQL persistence | 1 wk | ✅ |
| 3 | v0.4.0 | XGBoost ML model + Redis velocity | 2 wks | ✅ |
| 4 | v0.5.0 | Passport generation (ECDSA) | 2 wks | ✅ |
| 5 | v0.6.0 | API Gateway + JWT auth | 1 wk | ✅ |
| 6 | v0.7.0 | GNN async scoring (Kafka) | 2 wks | ✅ |
| 7 | v0.8.0 | Federated Learning coordinator | 2 wks | ✅ |
| 8 | v0.9.0 | ZKP layer (Groth16) | 3 wks | ✅ |
| 9 | v1.0.0-rc1 | Foreign bank verification | 2 wks | ✅ |
| 10 | v1.0.0 | Production hardening + K8s | 2 wks | ✅ |

**Total estimated duration**: ~19 weeks (~5 months)

---

<em>AML Passport Engineering Execution Plan v1.0.0 — Confidential</em>
