# Nigeria v1 — Build Plan

**Status:** Proposed — awaiting project-owner approval
**Date:** 2026-11-30
**Related:** [Architecture Deltas](Nigeria_v1_Architecture_Deltas.md), [Product Brief](Nigeria_v1_Product_Brief.md), [ADR-015](../adr/ADR-015_Desk_Tenancy_Commerce_and_Nigeria_First_Pricing.md)

Nine slices, each independently shippable, each ending with an acceptance test that runs in CI and a changelog entry at the bottom of this file. Estimate 5–6 weeks of solo work. Slice numbers are delivery order, not sales order: nothing is sold before the artifact exists and free customers have confirmed it (see Order of proof below).

Rule for every slice: **no slice may break the existing suite.** `ruff check app tests alembic && mypy && pytest -q` and `npx vitest run` must be green at the end of each slice, not just at the end of the plan.

## Order of proof — what must be true before money changes hands

The money slices are built early because they are cheap to build and expensive to retrofit, but **nothing charges anyone until the artifact works and real customers confirm it**. Each gate is a stop: no later gate starts because a calendar date arrived.

| Gate | Requires | Unlocks |
| --- | --- | --- |
| **1. It works internally** | Slice 6 acceptance: a generated Chapter 1 opens in Word with a working TOC, verified references, measured cost ≤ ₦150, no support needed | free customer confirmation |
| **2. Customers confirm it** | 10 free student chapters on their own topics, ≥6 accepted by the student without help, no request needing support to get a document | first paid pilot |
| **3. Money switches on** | Gates 1–2 passed, Slice 2 deployed, `BILLING_ENFORCEMENT` on, a replayed webhook credited exactly once | ₦10,000 pilots, `chapter_pack_1_3`, top-ups |
| **4. Desks buy** | Gate 3 passed; Slice 2 + Slice 3 deployed; desk isolation test passes against real Postgres | desk demos, monthly plans, white-label terms |
| **5. Channel** | Gates 3–4 | Slice 7 WhatsApp, then Slice 8 scale, Slice 9 hardening |

Slice 1 (cost control) is the exception: it can ship at any time because it is invisible to customers — it records cost and refuses over-budget actions, it never charges anyone or delivers anything.

Until Gate 1 passes there is no demo to give and no pilot to sell: the chat reply exists, the document does not (`app/modules/export` does not exist yet, and `app/api/routes` has no export route).

---

## Slice 0 — Baseline (0.5 day)

**Deliverable:** clean branch and a recorded baseline.
- Branch `feat/nigeria-v1` off `main`.
- Record current gate results in the changelog: backend test count/pass, frontend unit tests, e2e status.
- Confirm `/health` and the deployed backend answer before changes start.

**Acceptance:** CI on the branch is green and the baseline numbers are written down.
**Rollback:** delete the branch.

---

## Slice 1 — Cost control (3 days)

**Deliverable:** every AI action has a price, a token budget, and a measured cost.
- `app/modules/billing/domain/price_table.py` — action → credit price and token budget (`chapter: 2500₦`, `references: 1500₦`, `defence_pack: 3000₦`, `reformat: 2000₦`); the **student checkout SKUs**, which are not actions and carry no token budget (`chapter_pack_1_3: 7500₦`); plus the fixed monthly desk SKUs (`starter: 30000₦`, `desk: 60000₦`, `studio: 165000₦`, `founding_desk: 35000₦`, `extra_credit: 6000₦`, `volume_credit: 5500₦`) with **no cap on credits, seats, desks or students**, and **no `chapters_4_5` entry**, because those are never a credit — they are quoted manual work, priced per job outside the ledger. The `chapter_pack_1_3` is a checkout SKU, not an action: it charges the ledger for three chapter actions at ₦2,500 each and sells them as one payment, with no bundle discount — deliberately a quarter above the desk's ₦6,000 credit, so a desk's client cannot buy direct at the price the desk pays — and it sits below the ₦9,000-a-credit value ceiling in [Pricing and Unit Economics](Nigeria_v1_Pricing_and_Unit_Economics.md) §2.1.
- `app/ai/model_router.py` — cheap model for extraction/summarisation/formatting; premium only for paid drafting; refuses premium when the action's price cannot cover the estimated cost.
- `app/ai/token_estimate.py` — per-action budget enforcement before the provider call.
- `app/modules/writing/domain/conversation_context.py` — summarise instead of resending full history.
- `app/modules/knowledge/` — embedding cache keyed by content hash; no re-embedding of unchanged chunks.
- `app/ai/usage_repository.py` — record estimated naira cost per action beside token counts.

**Acceptance:** a full Chapter 1 generation reports ≤ ₦150 all-in from the usage ledger; an action whose budget exceeds its price is refused before any provider call; existing tests pass.
**Rollback:** feature flag `COST_ROUTING_ENABLED=false` restores current behaviour; migration is additive only.

---

## Slice 2 — Credits and Paystack (4 days)

**Deliverable:** money in, credits out, idempotently.
- `app/modules/billing/{domain,application,infrastructure,interface}` per [Architecture Deltas](Nigeria_v1_Architecture_Deltas.md) §1.
- `POST /billing/checkout` (server-side amount), `POST /billing/webhook` (signature verified), `GET /billing/balance`, `GET /billing/ledger`.
- Pre-flight credit check inside `AiUsageGuard.check`.
- Alembic migration: `credit_account`, `credit_ledger`, `payment`.
- Frontend: `BuyCreditsPage`, balance chip in chat, paywall on generate when balance is zero.

**Acceptance:** replayed webhook credits once; zero balance blocks generation with a clear message; ledger sums equal balance; a test-mode Paystack checkout grants exactly the purchased credits; a tampered amount is rejected.
**Rollback:** `BILLING_ENFORCEMENT=false` allows generation without credits while leaving the tables intact.

---

## Slice 3 — Desk tenancy (4 days)

**Deliverable:** one account, many student projects, isolated.
- `app/modules/desk/` (Desk, memberships, invites), `desk_id` on `agent`.
- Conditional one-Agent rule: enforced when `desk_id IS NULL`, lifted inside a desk.
- RLS: `app.current_desk_id` set per transaction in `database/session.py`; policies extended on `agent`, `project`, `research_document`, `conversation`, `chunk_embedding`.
- `DeskContext` in `core/dependencies.py`; owner/writer role checks.
- Frontend: desk switcher, client list, per-client project creation.

**Acceptance:** cross-desk isolation test passes against real Postgres (desk A cannot read desk B's project, document, conversation or embeddings); one desk runs 10 concurrent projects; existing cross-user isolation tests unchanged and green.
**Rollback:** migration adds nullable `desk_id`; dropping the column and disabling the desk routes restores current behaviour with no data loss.

---

## Slice 4 — Guides as data (4 days)

**Deliverable:** department format is configuration.
- `app/modules/guide/` with `GuideDefinition`/`GuideRule`, `guide` and `guide_version` tables.
- Seed five Nigerian guides: APA-7 business/social sciences, engineering report, education, sciences, generic APA 7. Keep the existing FELC template as an additional seed, clearly marked as a non-Nigerian example.
- `segment_templates.py` becomes a seed loader; `context_assembly.py` injects guide rules.
- Admin JSON import + preview endpoint.

**Acceptance:** switching a project's guide changes headings, TOC and reference style in output with no code change and no deploy; an invalid guide is rejected at import with a readable error.
**Rollback:** guides are additive rows; projects keep a nullable `guide_id` and fall back to the built-in default.

---

## Slice 5 — Verified references (3 days)

**Deliverable:** references that survive scrutiny.
- `app/ai/crossref.py` extended to batch lookup with caching; `unverified` status stored per reference.
- Reference normaliser to APA 7 / Harvard from Crossref metadata, never from model text.
- UI: reference list with verified/unverified badges; unverified entries cannot be silently emitted into the DOCX.

**Acceptance:** a fabricated DOI is flagged unverified and excluded from the export; a real DOI renders a complete APA 7 entry; a network failure degrades to "unverified" rather than inventing data.
**Rollback:** verification is a display layer; disabling it returns model-provided references with a warning banner.

---

## Slice 6 — DOCX and defence pack (5 days)

**Deliverable:** the artifact people pay for.
- `app/modules/export/application/render_docx.py`: cover, certification, TOC field, chapter numbering, hanging-indent references, page numbers, A4 margins.
- `app/modules/export/application/render_defence_pack.py`: 20 questions + answers from the project's own content, PDF.
- `app/api/routes/export.py`: `GET /projects/{id}/export.docx`, `POST /projects/{id}/defence-pack`.
- Provenance page listing every source and its verification status.

**Acceptance:** exported DOCX opens in Word with a working TOC that updates, and prints to A4 without overflow; golden-file test asserts styles and headings; export is gated on credits; the provenance page matches the sources actually used.
**Rollback:** route-level feature flag; no schema change beyond an optional `export` audit row.

---

## Slice 7 — WhatsApp channel (4 days)

**Deliverable:** a student can buy and receive a chapter without visiting the website.
- `app/api/routes/whatsapp.py`: webhook verify + handler; Meta Cloud API client with template messages.
- `app/modules/channels/application/`: per-number state machine (new → project → sources → generate → pay → deliver); reuses billing and export, no duplicated logic.
- OTP signup; Paystack link in chat; DOCX delivered as a document message; rate limiting via existing Postgres storage.

**Acceptance:** a tester with no web session completes signup → pay → DOCX delivery entirely in WhatsApp; abuse flood is rate-limited; a failed generation re-credits and says so in chat.
**Rollback:** disable the webhook route; web flow unaffected.

---

## Slice 8 — Retrieval and queue at scale (4 days)

**Deliverable:** 200-document projects stay fast; jobs survive restarts.
- pgvector + HNSW migration; single Postgres search path (delete `_search_sqlite`); hybrid BM25 + vector with rank fusion.
- Per-plan document quotas (free 20, student 200, desk 200/project) replacing the flat constant.
- Arq/RQ worker consuming `work_item` payloads; `WorkItemExecutorLoop` behind a feature flag; SSE status endpoint beside the existing poll endpoint.

**Acceptance:** p95 retrieval < 300 ms with 200 documents and ~8k chunks; worker killed mid-job resumes without duplicate output; existing async tests green with the queue enabled.
**Rollback:** flag returns to the polling executor; the vector column and index are additive.

---

## Slice 9 — Hardening (3 days)

**Deliverable:** the business can survive a bad day.
- Sentry on backend and worker with release tags; alert on error-rate spike and queue backlog.
- Daily Neon backup + one documented restore rehearsal into staging.
- Desk usage report (projects, credits, cost per project) for support conversations.
- Refund/regeneration policy expressed as ledger reasons, with an admin action.
- `docs/product/Nigeria_v1_Operations_Runbook.md` (short): restore, rotate keys, disable channels, respond to a chargeback.

**Acceptance:** kill a worker mid-generation → job retries and the user sees status, not a hang; restore a backup into staging and generate a chapter from it; Sentry receives a deliberately raised test error from both processes.
**Rollback:** observability is additive; the runbook is documentation.

---

## Definition of done

v1 is done when a stranger can execute the [Product Brief](Nigeria_v1_Product_Brief.md) §6 sentence end to end — signup by phone, guide selection, five sources, three chapters, Paystack payment, DOCX with working TOC and verified references, one regeneration — with no support contact, and the operator's measured cost for that session is ≤ ₦500.

## Demo script (used for desks, agents, and investors)

1. Open ScholarOS in the web app and start a project from the desk's topic. (The WhatsApp flow is a later Slice 7 channel, not a prerequisite for the desk demo.)
2. Pick a real topic (from the desk's own backlog) and choose the department guide.
3. Upload three PDFs and confirm they are ready in the project.
4. Pay ₦7,500 through the Paystack bank-transfer checkout for the `chapter_pack_1_3` SKU; show the credits in the ledger.
5. Generate Chapter 1 with those credits: show the draft, claim → source list, reference badges, then download the DOCX; open in Word; update the TOC field; print preview at A4.
6. Type a supervisor-style complaint into the regenerate box; show the revised section.
7. Switch to the desk view: the same project appears under the client. Show cost per project only after the Slice 9 desk usage report ships.

Total time target: **under 15 minutes**, on a phone, on mobile data.

Steps 4–6 and the desk-view portion of step 7 need Slice 2 and Slice 3 deployed and Gate 3 passed; complete the checkout before generating in step 5 so the demo account has credits. The cost-per-project display in step 7 additionally requires the Slice 9 desk usage report to have shipped. Steps 1–3 are permitted only after Gate 1 passes. Desk demos must also wait for Gate 4; step 1 uses the web app until the WhatsApp flow ships in Slice 7. Never show a payment step the product cannot complete.

---

## Changelog

| Date | Slice | Result | Gate |
| --- | --- | --- | --- |
| 2026-11-30 | 0 (docs) | Plan documents written; no code changed | docs only — suites not run |
| 2026-12-04 | 4b (chapters) | `app/modules/chapter/` shipped: `project_chapter` (pinned to `guide_version_id`, with a readable `guide_slug`/`guide_version` beside it) and `chapter_section` (the rule's `rule_key`/`name`/`position`/`instructions` copied at creation, nullable `content`); `POST /chapters` creates Chapters 1–3 from one guide version, `GET /chapters` shows the outline with each section's word count, `PUT /chapters/sections/{id}` stores a section's text (blank or oversized rejected, another account's section reported not found); a second guide on a started project is refused rather than re-shaping written work; the writing module's duplicate FELC rules are removed — `/writing/segment-templates` now reads the catalogue, which is the single source | backend full suite green (1210 passed, 12 skipped), ruff + mypy clean, 22 new chapter tests + the template tests moved to the catalogue |
| 2026-12-04 | 4a (guides as data) | `app/modules/guide/` shipped: `guide`/`guide_version` tables via an additive, guarded migration; five seeded Nigerian formats (APA 7 business/social sciences, engineering report, sciences IMRaD, education, generic APA 7) plus the FELC example marked non-Nigerian, loaded idempotently at startup; `GET /guides`, `GET /guides/{slug}` preview (chapters 1–3, ordered rules, department-confirmation note), `POST /guides/import` validating and never overwriting a version; chapters 4–5 listed for display only, never credited | backend full suite green (1188 passed, 12 skipped), ruff + mypy clean, 22 new tests; frontend unchanged |
| 2026-12-04 | 0 | Baseline recorded on `feat/nigeria-v1`: backend `1166 passed, 12 skipped` in 162.84s; frontend `16 files, 87 tests passed` in 7.43s; `GET https://scholaros-backend.fly.dev/health` → 200 `{"status":"ok"}`; unauth `/ai/usage` → 401 as expected; Playwright e2e not run (needs browsers + full stack). Finding from the same read: generation is chat-reply-only — there is no chapter or per-section draft model, segments are prompt instructions, and `ai_max_output_tokens = 4096` bounds one reply, so Chapters 1–3 cannot be produced as a project yet | gate green (docs only changed) |
| 2026-12-04 | 0 (docs) | Sequencing corrected: order-of-proof gates inserted so billing is built early but stays off until the DOCX works and free customers confirm it; demo script stops at step 3/6 until then | docs only — suites not run |
