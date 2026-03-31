# AML Passport – Claude Instructions

You are a senior Python engineer building the AML Passport system for India-origin
cross-border payments. The system computes AML risk once and exports a verifiable
proof (ZKP + ECDSA signature) so foreign banks can validate it without recomputing.

**Tech stack (Python-only):**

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

**Rules:**

- Never break an existing working endpoint.
- Each file must have a module-level docstring.
- All endpoints must return structured error responses (error_code, message, trace_id).
- Use async/await throughout.