# Nigeria v1 — Product Brief

**Status:** Proposed — awaiting project-owner approval
**Date:** 2026-11-30
**Owner:** Lead AI Software Engineer
**Related:** [ADR-015](../adr/ADR-015_Desk_Tenancy_Commerce_and_Nigeria_First_Pricing.md), [Pricing and Unit Economics](Nigeria_v1_Pricing_and_Unit_Economics.md), [Build Plan](Nigeria_v1_Build_Plan.md), [Go To Market](Nigeria_v1_Go_To_Market.md), [Metrics and Risk](Nigeria_v1_Metrics_and_Risk.md)

---

## 1. Positioning

> **Chapters, references and formatting your supervisor will accept.**

One line, two promises: the work survives supervision, and it happens in minutes rather than weeks. The product does not claim authorship; it claims structure, sourcing, referencing and submission-readiness.

Never used in marketing, UI copy, or sales scripts: "we write your project", "undetectable", "beat Turnitin", "AI-free", "guaranteed A".

---

## 2. Buyer map

| Actor | Pays? | For what | What they actually want |
| --- | --- | --- | --- |
| **Desk owner** (project centre, cyber café, freelance project writer) | Yes — ₦60,000/month for 10 Chapter 1–3 credits, no cap (₦35,000 for every desk signing before 2027-06-30) | Throughput and margin | Serve 3–5× more students at the same fee, with fewer revision loops. They charge students ₦50,000–100,000 per project today and keep Chapters 4–5 themselves, because those need the student's data. |
| **Student** (final-year, undergraduate and MSc) | Yes — per chapter or per pack | A draft that passes format and reference checks | To stop being sent back by the supervisor, and to spend less than a writer charges. |
| **Campus agent** (final-year student, class rep) | No — earns commission | 15% of the first payment only (₦1,125 on a ₦7,500 pack, ₦9,000 on a desk plan) | A side income from a tool they can demo in a group chat. |
| **Supervisor / lecturer** | **No** | — | Nothing to buy. They are the **approval gate**, not a customer: their rejections are the demand signal the product monetises. |

Institutional procurement (faculty budgets, TETFund lines) is explicitly **not** in v1. It remains a later, grant-funded possibility (see [Go To Market](Nigeria_v1_Go_To_Market.md) §7) and nothing in v1 is built for it.

---

## 3. The single v1 flow

A stranger must be able to complete this without help:

1. **Phone signup** — number + OTP. No email required, no password required.
2. **Project + guide** — title, department, institution, and a department guide chosen from a seeded list (or "generic APA 7").
3. **Sources** — upload 3–10 PDFs/DOCX, or paste a DOI list. Sources are optional but strongly prompted, because grounded output is the differentiator.
4. **Generate a chapter** — Chapter 1, 2 or 3 section by section. Chapters 4–5 are never generated: they need the student's own data and are quoted as manual work.
5. **Review** — read the draft alongside its claim → source list, its reference list with verification status, and a format checklist against the chosen guide.
6. **Pay** — Paystack checkout, credits deducted atomically; no subscription.
7. **Download DOCX** — cover page, certification page, TOC, chapter numbering, hanging-indent references, page numbers. Prints to A4.
8. **Regenerate** — free-text feedback ("supervisor said the objectives are vague") consumes one regeneration credit, capped per purchase.

Any flow that cannot be completed by a tester in under 20 minutes is not v1.

---

## 4. In scope (v1)

- Multi-tenant safety as it already exists: per-user isolation, RLS, verified-phone/email gate before AI spend.
- Credits and Paystack payments (card, transfer, USSD) with an auditable ledger.
- Desk accounts: one owner, optional writers, many student projects, one shared credit pool, white-label header.
- Five seeded Nigerian department guides, editable as data, importable as JSON.
- Referenced drafting with DOI verification against Crossref.
- DOCX export and a PDF defence pack (20 likely questions + answers drawn from the project's own content).
- WhatsApp channel for intake, payment link and delivery.
- Retrieval that stays fast at 200 source documents.

## 5. Out of scope (v1) — deliberately

| Excluded | Why |
| --- | --- |
| Detector evasion, "humanising", similarity-score manipulation | Regulatory, payment-processor and reputational risk; contradicts the product's stated integrity stance. |
| Fabricated or auto-invented citations | One invented DOI destroys the only trust signal the product has. |
| Institutional sales, supervisor accounts, cohort dashboards | Buyer does not exist at this stage in the target market (see [Go To Market](Nigeria_v1_Go_To_Market.md) §2). |
| Subscriptions, annual plans, freemium with unlimited usage | Seasonality and cash flow in the target market; usage must be prepaid. |
| Mobile apps, multi-language UI, plagiarism scoring, LMS integrations | No evidence of demand before first revenue. |
| Citation styles beyond APA 7 and Harvard | Cover 90% of programmes first. |

---

## 6. Success definition (testable by a stranger)

> v1 is successful when a final-year student in Nigeria, given only a phone number and five source PDFs, can sign up, pick their department's format, generate a complete Chapter 1–3 draft, pay ₦7,500 with a bank transfer, download a DOCX that opens in Word with a working table of contents and a verified APA reference list, and regenerate one section from supervisor feedback — in a single session, without contacting support, and with the whole thing costing the operator no more than ₦500 in model spend.

That sentence is the acceptance test for the product. Every build slice in [the Build Plan](Nigeria_v1_Build_Plan.md) is judged against it.

---

## 7. Non-negotiables carried over from the existing system

- Per-user and per-desk data isolation stays enforced at the database level, not only in application code.
- Every AI-triggering action passes the single usage checkpoint; no bypass path is added for billing or the WhatsApp channel.
- Provider choice remains configuration, never business logic.
- An authorship attestation is shown before the first paid generation, and the export carries a provenance page listing every source used.
