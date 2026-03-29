# Document Intelligence Service

A minimal, production-shaped FastAPI service that processes document extraction data through a configurable pipeline:

**Ingest → Validate → Match → Decide → Deliver**

---

## 🚀 Setup (≤ 3 commands)

```bash
pip install -r requirements.txt
export GROQ_API_KEY=your_api_key
uvicorn app.main:app --reload
```

---

## 📌 Endpoints

- `POST /validate` → Runs validation rules  
- `POST /match` → Performs LLM-assisted commodity matching  
- `POST /process` → Full pipeline (validate → match → decision)  
- `GET /health` → Service health check  

---

## 🧠 Design Overview

### 1. Envelope-Driven Architecture
The system operates on a **JSON execution envelope**.  
Each stage **enriches the envelope** without mutating upstream data.

---

### 2. Separation of Concerns

| Layer | Responsibility |
|------|---------------|
| Pydantic Models | Schema validation + structural invariants |
| Services | Business logic (validation, matching, routing) |
| Routes | API orchestration + error handling |

---

### 3. Validation Strategy

- Schema checks handled in **Pydantic validators**
- Business rules handled in **service layer**
- Confidence threshold is **config-driven (from envelope)**

---

### 4. Matching Strategy (Hybrid)

1. **Catalog Exact Match** (fast, deterministic)
2. **LLM Matching (LLaMA via Groq)** for semantic fallback

This reduces cost, latency, and improves reliability.

---

### 5. LLM Reliability Handling

- Strict JSON prompt
- Safe parsing (handles markdown + malformed output)
- Timeout handling (10s)
- Graceful fallback → `no_match`

👉 LLM failure **never crashes the pipeline**

---

### 6. Decision Routing

| Condition | Route |
|----------|------|
| All checks pass | `auto_approve` |
| Any failure + HITL enabled | `hitl_review` |
| Any failure + HITL disabled | `rejected` |

---



---

## ✅ What’s Implemented

- Validation microservice (schema + business rules)
- LLM-assisted matching using **Groq**
- Full pipeline `/process`
- Graceful error handling (no 500s)
- Structured audit logging
- 5 pytest test cases (happy path, failure cases, LLM failure)

---

## ⚠️ What’s Skipped (and Why)

### 1. Persistent Storage
- Catalog is in-memory  
- 👉 Kept simple for assignment scope

---

### 2. Advanced LLM Guardrails
- No retry  
- 👉 Would add in production system

---

### 4. Authentication / Security
- Not implemented  
- 👉 Out of scope for assignment

---

## 🔧 What I Would Improve

1. Add **LLM retry**
2. Move catalog to **database**
3. Add **structured JSON logging (ELK-ready)**
4. Improve **LLM output validation with strict schema enforcement**
5. Add **rate limiting and request tracing**

---

## 🧪 Running Tests

```bash
pytest
```

---

