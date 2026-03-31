<!-- markdownlint-disable MD024 MD033 -->
# AML PASSPORT

## India-Origin Cross-Border Compliance Layer

### Engineering Product Requirements Document

| Version | Status         | Date    | Owner       |
| ------- | -------------- | ------- | ----------- |
| 1.1.0   | Rev. (7 Fixes) | 2025-Q3 | Engineering |

---

## 1. Product Overview

AML Passport is a compliance infrastructure layer that enables Indian financial institutions to perform Anti-Money Laundering (AML) verification once and export a cryptographically verifiable proof — eliminating redundant AML checks across cross-border payment corridors.

- 🎯 **Mission**: Reduce cross-border AML redundancy from O(N) to O(1) via portable compliance proofs.
- 🔐 **Core Tech**: Zero-Knowledge Proofs + Federated Learning + Cryptographic Signatures.
- 🌍 **Strategy**: India-first deployment, expanding via bilateral regulatory agreements.

### 1.1 Problem Statement

Current cross-border payment flows require each intermediary institution to independently perform AML verification, creating cascading latency and cost:

**Current Flow:**

`User → [India Bank] → AML₁ → [Correspondent] → AML₂ → [Foreign Bank] → AML₃`

- Total Latency: `T_total = Σ(T_i)` for `i=1..N` `[O(N) complexity]`
- Each AML gate: 2–24 hours
- Full settlement: 1–3 days

**With AML Passport:**

`User → [India AML Engine] → Passport{R, ZKP, Sig} → [Foreign Bank] → Verify → Settle`

- Total Latency: `T_verify ≈ 50ms` `[O(1) complexity]`

### 1.2 Business Goals

| Metric                          | Current  | Target  | Priority |
| ------------------------------- | -------- | ------- | -------- |
| AML Processing Time             | 2–24 hrs | < 200ms | P0       |
| Cross-border Latency            | 1–3 days | < 5 min | P0       |
| False Positive Rate             | ~15%     | < 5%    | P0       |
| Cost per Transaction            | $8–15    | < $5    | P1       |
| Foreign Bank Acceptance Rate    | 0%       | > 70%   | P1       |
| Transactions per Day (capacity) | 100K     | 1M+     | P1       |

---

## 2. System Architecture

### 2.1 Component Overview

```text
┌─────────────────────────────────────────────────────────────────┐
│                        AML PASSPORT PLATFORM                    │
├────────────────┬────────────────┬────────────────┬─────────────┤
│  AML Engine    │ Passport Svc   │ Verify Engine  │ Fed Learn   │
│  (Scoring)     │ (ZKP + Sign)   │ (Foreign API)  │ (Model Sync)│
├────────────────┴────────────────┴────────────────┴─────────────┤
│                     Message Bus (Kafka)                         │
├──────────────────────────────────────────────────────────────── ┤
│  Redis Cache   │  PostgreSQL (Passports)  │  ClickHouse (Logs) │
└─────────────────────────────────────────────────────────────────┘
         ↑ SWIFT/ISO 20022                ↑ gRPC/REST
    Indian Banks                     Foreign Correspondent Banks
```

### 2.2 Service Breakdown

| Service                 | Language    | Framework          | Responsibility                           |
| ----------------------- | ----------- | ------------------ | ---------------------------------------- |
| `aml-engine`            | Python 3.11 | FastAPI + PyTorch  | ML-based risk scoring, GNN inference     |
| `passport-service`      | Python 3.11 | FastAPI + snarkjs  | ZKP generation, RBI signature issuance   |
| `verify-service`        | Python 3.11 | FastAPI + gRPC     | Passport validation for foreign banks    |
| `federated-coordinator` | Python 3.11 | Flower + FastAPI   | Federated model aggregation across banks |
| `gateway-api`           | Python 3.11 | FastAPI            | Auth, rate limiting, routing             |
| `admin-dashboard`       | Python 3.11 | Reflex / Streamlit | Ops tooling, monitoring UI               |

### 2.3 Data Flow (Sequence)

```text
Client              IndiaBank         AMLEngine        PassportSvc      ForeignBank
  │                    │                  │                 │                │
  │──initTransfer()───►│                  │                 │                │
  │                    │──scoreRequest()──►                 │                │
  │                    │                  │──riskScore=0.08─►│               │
  │                    │                  │                 │──generateZKP() │
  │                    │                  │                 │◄─passport{}─── │
  │                    │◄────passport{}───│                 │                │
  │                    │────────────────────────────────────►verify()        │
  │                    │                  │                 │◄──valid:true───│
  │◄──settlementConf───│                  │                 │                │
```

---

## 3. API Specifications

All APIs use JSON over HTTPS. Authentication via JWT Bearer tokens issued by the Identity Service. Foreign bank endpoints additionally require mTLS client certificates.

### 3.1 Endpoint Registry

⚠️ **Rate limits** are set for 3x peak headroom over the 1M txn/day SLA (avg 694 req/min → peak ~2,100 req/min).

| Endpoint                   | Method | Auth Required    | Rate Limit    |
| -------------------------- | ------ | ---------------- | ------------- |
| `/aml/score`               | POST   | Yes (JWT)        | 2,500 req/min |
| `/aml/passport`            | POST   | Yes (JWT)        | 2,500 req/min |
| `/aml/verify`              | POST   | Yes (mTLS + JWT) | 5,000 req/min |
| `/aml/passport/:id`        | GET    | Yes (JWT)        | 5,000 req/min |
| `/aml/passport/:id/revoke` | DELETE | Yes (JWT + RBI)  | 10 req/min    |
| `/fed/model/push`          | POST   | Yes (Bank mTLS)  | 5 req/hour    |
| `/fed/model/pull`          | GET    | Yes (Bank mTLS)  | 10 req/hour   |
| `/health`                  | GET    | No               | Unlimited     |

### 3.2 AML Score — POST `/aml/score`

#### Request Body

```json
{
  "sender_id": "string",
  "receiver_id": "string",
  "amount": 0.0,
  "currency": "string",
  "destination": "string",
  "payment_type": "string",
  "metadata": {
    "purpose_code": "string",
    "invoice_ref": "string",
    "device_fp": "string"
  }
}
```

#### Response Body

```json
{
  "request_id": "uuid",
  "risk_score": 0.08,
  "risk_band": "LOW",
  "confidence": 0.95,
  "flags": [
    { "rule_id": "string", "severity": "string", "description": "string" }
  ],
  "recommended_action": "APPROVE",
  "processing_ms": 120
}
```

#### Error Codes

| HTTP Code + Error         | Handling Guidance                              |
| ------------------------- | ---------------------------------------------- |
| `400 INVALID_INPUT`       | Validate all fields client-side before calling |
| `401 UNAUTHORIZED`        | Refresh JWT; check token expiry                |
| `422 SCORING_FAILED`      | Retry with exponential backoff (max 3x)        |
| `429 RATE_LIMITED`        | Respect Retry-After header; queue requests     |
| `503 SERVICE_UNAVAILABLE` | Failover to rule-based fallback scorer         |

### 3.3 Passport Generation — POST `/aml/passport`

⚠️ **SECURITY**: `risk_score` has been removed from this payload.

#### Request Body

```json
{
  "score_request_id": "uuid",
  "destination_bic": "string",
  "ttl_hours": 1
}
```

#### Response Body

```json
{
  "passport_id": "uuid",
  "issued_at": "ISO8601",
  "expires_at": "ISO8601",
  "risk_score": 0.08,
  "risk_band": "LOW",
  "zk_proof": {
    "proof": "string",
    "public_inputs": ["string"],
    "circuit_id": "string"
  },
  "signature": {
    "value": "string",
    "algorithm": "ES256",
    "key_id": "string"
  },
  "issuer": "RBI-AML-GRID-v1"
}
```

### 3.4 Passport Verification — POST `/aml/verify`

#### Request Body

```json
{
  "passport_id": "uuid",
  "passport_blob": "string",
  "verifier_bic": "string"
}
```

#### Response Body

```json
{
  "valid": true,
  "action": "APPROVE",
  "passport_id": "uuid",
  "risk_band": "LOW",
  "verified_at": "ISO8601",
  "expiry_status": "VALID",
  "verification_ms": 45
}
```

---

## 4. Data Models & Schema

### 4.1 Passport Entity

| Field               | Type         | Required | Constraints   | Description                         |
| ------------------- | ------------ | -------- | ------------- | ----------------------------------- |
| `passport_id`       | UUID (PK)    | Yes      | UNIQUE        | Globally unique passport identifier |
| `sender_id`         | VARCHAR(64)  | Yes      | INDEXED       | Internal sender user ID             |
| `receiver_bic`      | CHAR(11)     | Yes      | INDEXED       | ISO 9362 BIC of receiving bank      |
| `risk_score`        | DECIMAL(5,4) | Yes      | 0.0000–1.0000 | Normalized AML risk score           |
| `risk_band`         | ENUM         | Yes      | LOW/MED/HIGH  | Categorical risk bucket             |
| `zk_proof`          | TEXT         | Yes      | —             | Base64-encoded zk-SNARK proof       |
| `signature`         | TEXT         | Yes      | ECDSA ES256   | RBI cryptographic signature         |
| `circuit_version`   | VARCHAR(16)  | Yes      | SEMVER        | ZKP circuit version string          |
| `issued_at`         | TIMESTAMPTZ  | Yes      | UTC           | Passport issuance timestamp         |
| `expires_at`        | TIMESTAMPTZ  | Yes      | UTC           | Expiry; default issued_at + 24h     |
| `revoked_at`        | TIMESTAMPTZ  | No       | NULL if valid | Revocation timestamp                |
| `revocation_reason` | VARCHAR(255) | No       | —             | Reason code if revoked              |
| `created_at`        | TIMESTAMPTZ  | Yes      | DEFAULT NOW() | DB insert time                      |
| `version`           | INTEGER      | Yes      | DEFAULT 1     | Optimistic locking version          |

### 4.2 Risk Score Event (Kafka Topic: `aml.score.events`)

```json
{
  "event_id": "uuid",
  "event_type": "SCORE_COMPUTED",
  "timestamp": "ISO8601",
  "payload": {
    "request_id": "uuid",
    "sender_id": "string",
    "risk_score": 0.08,
    "risk_band": "LOW",
    "model_version": "string",
    "feature_hash": "string"
  }
}
```

---

## 5. ML System Design

### 5.1 Model Architecture

⚠️ **LATENCY FIX** — Decoupled Inference Pipeline

**SYNCHRONOUS fast path** — must complete within 200ms p99 SLA:

```python
score_fast(x) = λ₃·Rules(x_rule) + λ_cache·CachedML(x)
```

**ASYNCHRONOUS deep path** — runs via Kafka consumer, no SLA constraint:

```python
score_deep(x) = λ₁·Transformer(x_seq) + λ₂·GNN(x_graph) + λ₃·Rules(x_rule)
# λ₁=0.50, λ₂=0.35, λ₃=0.15
```

⚠️ **ARCHITECTURE FIX** — FL/GNN Paradox

- **FEDERATED (Transformer + Rules only)**: Each bank trains locally. FedAvg aggregates weights.
- **CENTRALIZED (GNN only)**: Central AML Engine maintains a pseudonymized edge list: `edge(hash(sender_id), hash(receiver_id), amount_bucket, timestamp)`.

### 5.2 Feature Registry

| Feature Name            | Type  | Source       | Description                           |
| ----------------------- | ----- | ------------ | ------------------------------------- |
| `txn_amount_norm`       | float | Transaction  | Log-normalized transaction amount     |
| `velocity_1h`           | int   | Redis        | Sender txn count in last 1 hour       |
| `velocity_24h`          | int   | Redis        | Sender txn count in last 24 hours     |
| `geo_risk_score`        | float | Static Table | FATF-rated destination country risk   |
| `sender_graph_deg`      | int   | Graph DB     | Sender node degree in txn network     |
| `receiver_graph_deg`    | int   | Graph DB     | Receiver node degree in txn network   |
| `shared_neighbor_ratio` | float | GNN          | Ratio of shared 2-hop neighbors       |
| `round_amount_flag`     | bool  | Rules        | Amount is a suspiciously round number |
| `new_account_flag`      | bool  | Rules        | Sender account < 30 days old          |
| `purpose_mismatch_flag` | bool  | Rules        | Purpose code inconsistent with amount |
| `device_risk_score`     | float | Device FP    | Device fingerprint risk signal        |
| `hour_of_day`           | int   | Timestamp    | Hour of transaction (0–23)            |

### 5.3 Loss Function

```python
L = α·FP_rate + β·FN_rate + γ·Latency_penalty
# α = 1.0, β = 10.0, γ = 0.1
```

### 5.4 Federated Learning Protocol

```python
θᵢ_new = θᵢ_old - η · ∇Lᵢ(θᵢ)
θ_global = Σᵢ (nᵢ / N) · θᵢ_new
θᵢ_upload = θᵢ_new + N(0, σ²·I)
```

---

## 6. Non-Functional Requirements

| NFR Category          | SLA Target    | Measurement Method      | Escalation Threshold       |
| --------------------- | ------------- | ----------------------- | -------------------------- |
| AML Scoring Latency   | p99 < 200ms   | Prometheus histogram    | > 500ms triggers PagerDuty |
| Passport Generation   | p99 < 2s      | Prometheus histogram    | > 5s triggers PagerDuty    |
| Verification Latency  | p99 < 50ms    | Prometheus histogram    | > 200ms triggers alert     |
| API Availability      | 99.95% uptime | Uptime Robot (external) | < 99.9% in 5min window     |
| Throughput            | 1M txn/day    | Kafka consumer lag      | Lag > 10K events           |
| Data Durability       | 99.9999%      | PostgreSQL replication  | Any replica lag > 1min     |
| Security — Encryption | TLS 1.3 min   | SSL Labs scan (weekly)  | Any TLS 1.2 negotiation    |
| Model Accuracy        | F1 > 0.92     | Weekly eval pipeline    | F1 drops below 0.88        |

---

## 7. Tech Stack & Infrastructure

### 7.1 Core Stack

| Layer                | Technology              | Justification                       |
| -------------------- | ----------------------- | ----------------------------------- |
| `API & Routing`      | Python 3.11 + FastAPI   | High-performance async Python stack |
| `ML Inference`       | Python 3.11 + PyTorch   | Dynamic graphs; production-grade    |
| `Crypto / ZKP`       | Python + snarkjs        | Standardized on single-language ops |
| `ML Framework`       | PyTorch 2.x             | Native Python performance           |
| `GNN`                | DGL                     | Best-in-class GNN ops               |
| `Federated Learning` | Flower (flwr)           | Python-native FL orchestration      |
| `Frontend Ops`       | Streamlit / Reflex      | Rapid internal tooling in Python    |
| `Message Bus`        | Apache Kafka 3.x        | High-throughput event streaming     |
| `Primary DB`         | PostgreSQL 16           | ACID compliance; row-level security |
| `Cache`              | Redis 7 (cluster)       | Sub-ms velocity counters            |
| `Analytics`          | ClickHouse              | Columnar; sub-second queries        |
| `Orchestration`      | Kubernetes              | Horizontal pod autoscaling          |
| `Service Mesh`       | Istio                   | mTLS between services               |
| `Observability`      | Prometheus + Grafana    | Metrics collection; alerting        |
| `Tracing`            | OpenTelemetry + Jaeger  | Distributed trace correlation       |
| `ZKP Library`        | zk-SNARKs (Groth16)     | Fastest proof verification          |
| `Key Management`     | HashiCorp Vault         | RBI signing key rotation            |
| `CI/CD`              | GitHub Actions + ArgoCD | GitOps deployment                   |

### 7.2 Directory Structure

```text
aml-passport/
├── services/
│   ├── aml-engine/          # Python — ML scoring service
│   ├── passport-service/    # Python — ZKP + signature generation
│   ├── verify-service/      # Python — foreign bank verification
│   ├── federated/           # Python — Flower FL coordinator
│   └── gateway/             # Python — API gateway
├── infra/
│   ├── k8s/                 # Kubernetes manifests
│   ├── terraform/           # Cloud infrastructure as code
│   └── helm/                # Helm charts
├── ml/
│   ├── training/            # Offline training pipelines
│   ├── evaluation/          # Model eval + drift detection
│   └── circuits/            # ZKP circuit definitions
├── contracts/               # API contracts (OpenAPI + Protobuf)
└── docs/
```

---

## 8. Security Architecture

### 8.1 ZKP Circuit Design

⚠️ **SECURITY FIX** — ZKP Substitution Attack: The fix binds the proof cryptographically to the specific transaction by including `transaction_hash` as a mandatory public input.

**Circuit constraints proven:**

- `risk_score < THRESHOLD`
- `H(raw_features) == feature_hash`
- `H(sender||receiver||amount||currency) == transaction_hash (public input)`

### 8.2 Key Management

⚠️ **PERFORMANCE FIX** — HSM Bottleneck: use a session key pattern.

- RBI master signing key stored in HSM.
- HSM signs a short-lived session key (valid 1 hour).
- `passport-service` holds session key in memory via Vault Agent Sidecar.

### 8.3 Threat Model

| Threat                     | Attack Vector                | Mitigation                                   |
| -------------------------- | ---------------------------- | -------------------------------------------- |
| Passport Forgery           | Crafted fake passport        | ECDSA signature via session key              |
| Score Substitution (FIXED) | Bank passes fabricated score | `risk_score` removed from passport request   |
| ZKP Substitution (FIXED)   | Reuse ZKP from $10 txn       | `transaction_hash` added as ZKP public input |
| Score Manipulation         | Adversarial inputs           | Input validation; feature bounds checking    |
| Transaction Splitting      | Smurfing attack across banks | Central pseudonymized edge list + GNN        |
| Model Poisoning (FL)       | Malicious bank gradient push | Gradient clipping; anomaly detection         |
| Replay Attack              | Reuse expired passport       | TTL reduced to 1h; idempotency log           |
| HSM Bottleneck (FIXED)     | Latency breaks 2s SLA        | Session key pattern via Vault                |
| Side-Channel Leak          | Timing attacks on ZKP        | Constant-time proof generation               |
| API Abuse                  | Bulk score-then-discard      | Rate limiting per bank (2,500/min)           |

---

## 9. Testing Strategy

| Test Type         | Coverage Target | Tool               | Scope                        |
| ----------------- | --------------- | ------------------ | ---------------------------- |
| Unit Tests        | > 80% coverage  | pytest / go test   | Functions, inference, crypto |
| Integration Tests | All API paths   | pytest + httpx     | Service-to-service calls     |
| Contract Tests    | 100% endpoints  | Pact / OpenAPI     | API schemas                  |
| Load Tests        | 1M txn/day      | k6                 | Sustained + spike            |
| Security Tests    | OWASP Top 10    | Semgrep, OWASP ZAP | All public endpoints         |
| ML Model Tests    | F1 > 0.92       | Eval pipeline      | Accuracy, fairness, drift    |
| Chaos Engineering | N/A             | Chaos Monkey       | Service failure recovery     |

---

## 10. Engineering Roadmap

| Phase                   | Timeline    | Deliverables                                                             |
| ----------------------- | ----------- | ------------------------------------------------------------------------ |
| Phase 0: Foundation     | Month 1–2   | Monorepo setup, PostgreSQL schema, Kafka, Base Docker images             |
| Phase 1: MVP            | Month 3–4   | AML scoring API, Basic passport (no ZKP), Mock verify API                |
| Phase 2: ML + ZKP       | Month 4–6   | PyTorch AML model, Groth16 ZKP circuit, Redis velocity counters          |
| Phase 3: Federated      | Month 6–8   | Flower coordinator, Pilot with 2 banks, GNN integration, Drift detecting |
| Phase 4: Corridor Pilot | Month 8–10  | India–Singapore pilot, MAS-connected verify API, E2E testing             |
| Phase 5: Production     | Month 10–12 | Multi-AZ deployment, RBI certification, Bilateral agreement signed       |

---

## 11. Open Engineering Questions

| #   | Question                                | Options / Decision                          | Owner             | Status   |
| --- | --------------------------------------- | ------------------------------------------- | ----------------- | -------- |
| 1   | ZKP circuit: Groth16 vs PLONK?          | Groth16 recommended for v1 due to SLA       | Crypto Lead       | OPEN     |
| 2   | Passport storage: DB vs on-chain?       | PostgreSQL, Fabric, IPFS                    | Arch Lead         | OPEN     |
| 3   | Federated aggregation tech?             | FedAvg chosen for v1, SecAgg Phase 3        | ML Lead           | OPEN     |
| 4   | Liability framework for verified fraud? | Issuer vs shared vs insurance               | Legal + Product   | OPEN     |
| 5   | Revocation propagation?                 | RESOLVED: Short TTL (1h) eliminates need    | Backend Lead      | RESOLVED |
| 6   | GNN: DGL vs PyG?                        | RESOLVED: DGL chosen                        | ML Lead           | RESOLVED |
| 7   | Central edge list governance?           | Banks must opt-in; need IRB approval        | Legal + ML Lead   | OPEN     |
| 8   | `transaction_hash` fields?              | SHA-256(sender\|receiver\|amount\|currency) | Crypto + API Lead | OPEN     |

---

## 12. Architecture Decision Records (ADRs)

**ADR-001** Passport-service fetches risk score internally (no client-supplied score)

- Status: ACCEPTED — v1.1.0

**ADR-002** transaction_hash added as mandatory ZKP public input

- Status: ACCEPTED — v1.1.0

**ADR-003** HSM session key pattern for per-transaction signing

- Status: ACCEPTED — v1.1.0

**ADR-004** Decoupled ML inference: synchronous rules fast path + async GNN/Transformer

- Status: ACCEPTED — v1.1.0

**ADR-005** GNN uses centralised pseudonymised edge list; FL scope limited to Transformer + Rules

- Status: ACCEPTED — v1.1.0

**ADR-006** Passport TTL reduced to 1 hour; synchronous revocation infrastructure deferred

- Status: ACCEPTED — v1.1.0

---

## 13. Changelog

| Version | Date    | Author      | Changes                                                    |
| ------- | ------- | ----------- | ---------------------------------------------------------- |
| 1.1.0   | 2025-Q3 | Arch Review | Added ADR-001 to ADR-006; Decoupled ML. Fixed rate limits. |
| 1.0.0   | 2025-Q3 | Engineering | Initial PRD draft                                          |

<em>AML Passport PRD v1.2.0 — Engineering Edition (w/ ADRs & Changelog) — Confidential</em>
