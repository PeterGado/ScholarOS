# Nigeria v1 — Architecture Deltas

**Status:** Proposed — awaiting project-owner approval
**Date:** 2026-11-30
**Related:** [ADR-015](../adr/ADR-015_Desk_Tenancy_Commerce_and_Nigeria_First_Pricing.md), [Build Plan](Nigeria_v1_Build_Plan.md)

This document lists every structural change the commerce/Nigeria direction requires, mapped to the code that exists today, and states explicitly what does **not** change. It is not a redesign: the modular monolith, provider gateway, storage abstraction and RLS isolation all survive intact.

---

## 0. What stays untouched

| Concern | Why it survives |
| --- | --- |
| Modular monolith (ADR-003) | Desk and billing are new modules beside the existing ones, not a service split. |
| Provider gateway (ADR-002) | `app/ai/providers/factory.py` still selects by configuration; model routing is added *behind* the same interface. |
| Storage abstraction (ADR-004) | Content-addressed object storage already handles R2/S3; larger corpora need no new storage layer. |
| Async executor (ADR-006/ADR-014) | Work items remain the unit of async work; only the transport (polling → queue/SSE) changes. |
| Auth and RLS (ADR-010/011/013) | Sessions, bcrypt, tokens, per-transaction RLS context stay. Desk scoping extends the policy predicate; it does not replace it. |
| Existing document/knowledge/writing modules | Their use cases remain the generation path. Billing wraps them; it does not fork them. |

---

## 1. Credits and payments (new module `app/modules/billing/`)

**What:** prepaid credit balances for users and desks, a ledger, Paystack checkout, and an idempotent webhook.

**Why:** the current system has no notion of money. `AiUsageGuard` tracks tokens only, and `ai_daily_token_cap_per_user` defaults to `None` — enforcement and bookkeeping are both off unless configured.

**Where:**
- `backend/app/modules/billing/domain/` — `CreditAccount`, `LedgerEntry`, `Payment`, `PriceTable`.
- `backend/app/modules/billing/application/` — `GrantCredits`, `DebitCredits`, `CreateCheckout`, `HandleWebhook`, `GetBalance`.
- `backend/app/modules/billing/infrastructure/models.py` — `credit_account`, `credit_ledger`, `payment`.
- `backend/app/api/routes/billing.py` — `POST /billing/checkout`, `POST /billing/webhook`, `GET /billing/balance`.
- `AiUsageGuard.check` gains a credit-balance consult before any provider call.

**Schema:**
```
credit_account(id, owner_type[user|desk], owner_id, balance, updated_at)
credit_ledger(id, account_id, delta, reason, action_key, external_ref UNIQUE, created_at)
payment(id, account_id, amount_kobo, provider_ref UNIQUE, status, raw_payload_jsonb, created_at)
```

**Risk:** double-crediting on webhook replay → mitigated by the unique `external_ref` and a single transaction per grant. **Risk:** client-supplied amounts → mitigated by server-side price table only.

**Lands:** step 2. Everything else depends on it.

---

## 2. Desk tenancy (`app/modules/desk/`, changes to `agent`)

**What:** `Desk → many Agents`, with owner/writer roles and a shared credit pool. Lifts the one-Agent-per-user invariant (MVP-029/030, ADR-009) without deleting it for student accounts.

**Why:** a project centre serves 10–40 students; one project per account makes the desk channel impossible.

**Where:**
- `backend/app/modules/desk/domain/` — `Desk`, `DeskMembership(role)`, `DeskInvite`.
- `backend/app/modules/desk/infrastructure/models.py` — `desk`, `desk_membership`, `desk_id` FK added to `agent`.
- `app/modules/agent/application/create_agent.py` — creation now takes an owner context of either a user or a desk; the one-per-user rule applies only when `desk_id IS NULL`.
- `backend/app/database/session.py` RLS context — add `app.current_desk_id`; policies on `agent`, `project`, `research_document`, `conversation` become `user_id = current_user OR desk_id = current_desk`.
- `backend/app/core/dependencies.py` — resolve `DeskContext` alongside the user context.

**Risk:** an RLS predicate mistake leaks one desk's student projects to another. **Mitigation:** the existing cross-user isolation test suite is duplicated as cross-desk, and the RLS policy is exercised in CI against real Postgres, not SQLite.

**Lands:** step 3, after billing (a desk without credits is pointless).

---

## 3. Department guides as data (`app/modules/guide/`)

**What:** replace the in-code `SEGMENT_TEMPLATES`/`FELC UNIMAS` constant with DB-backed guide definitions: preliminary pages, chapter order, heading rules, reference style, TOC requirements, page numbering.

**Why:** the hard-coded UNIMAS FELC guide is a Malaysian template in a Nigeria-first product. Every institution differs; encoding each one in Python does not scale and cannot be edited by the desks who know the format.

**Where:**
- `backend/app/modules/guide/domain/` — `GuideDefinition`, `GuideSection`, `GuideRule`.
- `backend/app/modules/guide/infrastructure/` — `guide`, `guide_version`; seeded with five Nigerian guides.
- `app/modules/writing/domain/segment_templates.py` — becomes a seed loader; `get_segment_template()` reads from the guide repository.
- `app/modules/writing/domain/context_assembly.py` — injects guide rules into the drafting prompt.
- Export (`app/modules/export/`) reads the same definition to build headings, TOC and numbering.

**Risk:** a malformed guide produces malformed documents. **Mitigation:** schema validation at import, a preview endpoint that renders the formatting skeleton before any generation is paid for.

**Lands:** step 4.

---

## 4. Retrieval at real corpus size (`knowledge`)

**What:** pgvector + HNSW, hybrid BM25 + vector scoring, single Postgres search path, per-plan document caps.

**Why:** today `rank_by_similarity()` (`app/modules/knowledge/domain/vector_similarity.py`) does an O(N) brute-force cosine in Python over every chunk in the account, and `_search_sqlite()` / `_search_postgres()` are two query dialects that must stay behaviourally identical. At 20 documents that is fine; at 200 it is a latency and memory problem, and at 2,000 it is a product failure.

**Where:**
- `backend/alembic/versions/` — `CREATE EXTENSION vector`, `chunk_embedding.embedding vector(768)`, HNSW index.
- `app/modules/knowledge/infrastructure/repositories.py` — one `_search_postgres` using `ORDER BY embedding <=> :q` fused with `ts_rank`; delete `_search_sqlite` (SQLite remains for unit tests only, with the brute-force ranker kept as a pure test fixture).
- `app/modules/document/application/use_cases.py` — `MAX_RESEARCH_DOCUMENTS_PER_PROJECT` becomes a per-plan quota (free 20, student 200, desk 200/project).

**Risk:** extension unavailable on the managed Postgres → verify on Neon before step 8; fallback is `ivfflat`.

**Lands:** step 8, before desks with large corpora.

---

## 5. Durable queue and live status (`workers`, `api`)

**What:** Arq (or RQ) on Redis/Postgres replacing executor polling; SSE for chat and generation status.

**Why:** `WorkItemExecutorLoop` polls the DB, and the client polls `GET /chat/.../status`. Multi-machine safe (ADR-014) but not observable, not back-pressured, and it couples user-visible latency to poll intervals.

**Where:**
- `backend/app/workers/executor.py` — `WorkItemExecutorLoop` becomes a queue consumer; `payloads.py` unchanged in shape.
- `backend/app/modules/writing/application/chat.py` — `GetChatReplyStatusUseCase` retained for compatibility, SSE added beside it.
- `backend/app/main.py` — queue worker startup behind a role flag so the web process does not run it.

**Risk:** double execution during migration → jobs must be idempotent by `work_item.id` (already mostly true), and the old loop stays behind a feature flag for one release.

**Lands:** step 8.

---

## 6. DOCX export (`app/modules/export/`)

**What:** a styled DOCX renderer and a PDF defence pack.

**Why:** there is no export endpoint anywhere today. Researchers submit Word documents; without this the product is a chat window that produces text to copy.

**Where:**
- `app/modules/export/application/render_docx.py` — `python-docx`, styles for cover/certification/TOC/chapters/references, A4 margins, page numbers, hanging indents.
- `app/modules/export/application/render_defence_pack.py` — PDF via ReportLab/WeasyPrint.
- `app/api/routes/export.py` — `GET /projects/{id}/export.docx`, `POST /projects/{id}/defence-pack`.
- Provenance page: every source used, with DOI verification status.

**Risk:** Word/LibreOffice rendering differences. **Mitigation:** golden-file test that opens the output with `python-docx` and asserts structure, plus one manual Word check per release.

**Lands:** step 6. This is the slice that makes the first sale possible.

---

## 7. WhatsApp channel (`app/modules/channels/whatsapp/`)

**What:** Cloud API webhook, OTP signup, project intake, payment link, DOCX delivery as a document message.

**Why:** in the target market the front door is WhatsApp, not a landing page; phone-first accounts also reduce payment friction.

**Where:**
- `app/api/routes/whatsapp.py` — webhook verification + message handler.
- `app/modules/channels/application/` — state machine per phone number (new → project → sources → generate → pay → deliver).
- Reuses billing and export directly; no duplicated business logic.

**Risk:** Meta template approval and per-conversation cost; message flood abuse. **Mitigation:** template pre-approval, per-number rate limit in the existing Postgres rate-limit storage, and a kill switch.

**Lands:** step 7.

---

## 8. Hardening (`core`, ops)

- Sentry on backend and worker (`app/main.py`, `workers/executor.py`), release tagging.
- Daily Neon backup plus one documented restore rehearsal per quarter.
- Desk usage report: projects created, credits consumed, cost per project.
- Refund/regeneration policy enforced through `credit_ledger` reasons, not manual edits.

**Lands:** step 9.

---

## 9. Ordering constraint (why this sequence)

`billing` → `desk` → `guides` → `references` → `export` → `whatsapp` → `retrieval/queue` → `hardening`.

Billing first because every other delta either charges credits or must not break billing. Desk tenancy before guides because guides are chosen per project and desks create most projects. Export before the WhatsApp channel because the channel delivers the export. Retrieval and queue last because they are the only changes that can be made invisible to users if done correctly, and the riskiest to make while revenue is live.
