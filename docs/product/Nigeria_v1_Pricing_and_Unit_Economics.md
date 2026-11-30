# Nigeria v1 — Pricing and Unit Economics

**Status:** Proposed — awaiting project-owner approval
**Date:** 2026-11-30
**Related:** [Product Brief](Nigeria_v1_Product_Brief.md), [Architecture Deltas](Nigeria_v1_Architecture_Deltas.md), [Metrics and Risk](Nigeria_v1_Metrics_and_Risk.md)

---

## 1. The price anchor

The benchmark is not ChatGPT. It is the **project writer**: ₦50,000–100,000 for a full Chapter 1–5 project, ₦3,500–5,000 per chapter from freelance writers, ₦29,500 for a five-chapter package at `finalyear.net` (checked 2026), ₦5,000/page at agency rates. Typing, printing and binding are charged on top.

Every price below is justified as "a fraction of the writer's fee for something the student reviews and submits themselves". That framing survives the integrity objection, and it is true: the student still has to read, verify and defend the work.

---

## 2. Price table

### 2.1 Students (self-serve, prepaid credits)

| Offer | Price | Includes |
| --- | --- | --- |
| Chapter 1 / 2 / 3 | ₦2,500 each | Grounded draft, references, guide formatting, 1 regeneration |
| Chapter 4 / 5 | ₦3,500 each | Same, plus results/discussion structure |
| Project pack, Ch. 1–3 | ₦15,000 | All three chapters, ₦3,000 cheaper than à la carte |
| Project pack, Ch. 1–5 | ₦25,000 | All five chapters |
| Verified reference list | ₦1,500 | DOI checked against Crossref, APA 7 / Harvard, flagged entries removed |
| Defence pack | ₦3,000 | 20 likely questions + answers from the project's own content, slide outline |
| Reformat an existing project | ₦2,000 | Guide compliance, TOC, references; no generation |
| Topic shortlist + Chapter 1 outline | **Free** | The acquisition hook; no phone verification beyond OTP |

Regenerations: one included per chapter; further regenerations ₦500 each. This is the guard against a single credit being used as unlimited compute.

### 2.2 Desks (project centres, cyber cafés, freelance writers)

| Offer | Price | Includes |
| --- | --- | --- |
| Desk plan | **₦45,000/month** | 30 project credits, 3 seats (owner + 2 writers), white-label header, per-client isolation, DOCX export |
| Additional project credit | ₦1,800 | Bought in packs of 10 (₦18,000) |
| Extra seat | ₦8,000/month | Writer login with scoped access |
| Annual prepay | ₦450,000/year | 2 months free; cash-flow friendly for the desk |

A **project credit** is one complete Chapter 1–3 generation plus references and export. Chapters 4–5 consume half a credit each. A desk charging its own clients ₦50,000–100,000 per project, at ₦1,800 of platform cost, keeps roughly 96% of the fee before its own labour — which is the entire sales argument.

### 2.3 Campus agents

- 15% of a referred student's first payment, plus ₦500 per credit they sell.
- Paid monthly by transfer, minimum ₦5,000.
- No inventory, no upfront cost, unique code per agent.

### 2.4 What is never done

No subscription for students, no unlimited tier, no "free forever" plan, no per-token pricing shown to users (credits are the unit), no refunds in cash — failed generations are re-credited automatically.

---

## 3. Cost model

Planning rate: **₦1,500 = $1** (review quarterly; see §6).

### 3.1 Per-chapter cost

| Component | Assumption | Cost (USD) | Cost (₦) |
| --- | --- | --- | --- |
| Draft generation | 60k input + 20k output tokens on a flash-lite-class model ($0.10 / $0.40 per M) | $0.014 | ₦21 |
| Source extraction + embeddings | 60k tokens embedded, cached by content hash ($0.15/M) | $0.009 | ₦14 |
| Reference verification | 20 Crossref calls, cached | ~$0.000 | ₦0 |
| Retries / overhead | ×1.6 on the above | $0.023 | ₦35 |
| **Target all-in** | | **≤ $0.10** | **≤ ₦150** |

At the target, a ₦2,500 chapter carries **94% gross margin**, a ₦15,000 pack **97%**, and a desk project credit at ₦1,800 **92%**. If a premium model is used for drafting, cost rises to roughly ₦350–500 per chapter — which is why the rule in §3.2 exists.

### 3.2 The hard rule

> **No premium model call and no reranker may run without a credit charge attached to it.**

Implementation: every AI-triggering use case already passes `AiUsageGuard.check` (`backend/app/ai/usage_guard.py`). The billing module adds a pre-flight credit check in the same place, and the model router refuses a premium model when the action's credit price does not cover its estimated cost. A request that cannot be funded is refused *before* the provider call, never after.

### 3.3 Fixed monthly costs (planning)

| Item | ₦/month | Note |
| --- | --- | --- |
| Fly.io backend (2 machines) | ~₦15,000 | Existing ADR-014 setup |
| Neon Postgres | ~₦30,000 | Grows with desks; pgvector storage included |
| Vercel frontend | ₦0–7,500 | Hobby until traffic justifies Pro |
| Object storage (R2/S3) | ~₦7,500 | 20MB/document; desks dominate |
| WhatsApp Cloud API | ~₦15,000 | Per-conversation pricing, Nigeria rate |
| Paystack | 1.5% + ₦100 per transaction | Local cards; 3.9% international |
| Support / airtime | ₦40,000 | Founder-run, WhatsApp-first |
| **Total before marketing** | **≈ ₦115,000** | |

Break-even: **≈ 46 chapters/month**, or **3 desk plans**, or **8 project packs**. That is the number that matters in month one.

---

## 4. Margin table

| Offer | Price | Variable cost | Gross margin | Break-even at fixed cost |
| --- | --- | --- | --- | --- |
| Chapter | ₦2,500 | ₦150 | ₦2,350 (94%) | 49 chapters |
| Project pack Ch. 1–3 | ₦15,000 | ₦450 | ₦14,550 (97%) | 8 packs |
| Project pack Ch. 1–5 | ₦25,000 | ₦900 | ₦24,100 (96%) | 5 packs |
| Desk plan | ₦45,000 | ₦5,400 (30 credits) | ₦39,600 (88%) | 3 desks |
| Defence pack | ₦3,000 | ₦300 | ₦2,700 (90%) | 43 packs |

Fixed costs are covered at roughly **₦150,000/month of revenue**, which at the plan's month-3 target of ₦450,000–700,000 leaves ₦300,000–550,000 before marketing and founder time.

---

## 5. Payment mechanics

- **Paystack** is the only processor in v1: card, bank transfer, USSD, and Paystack's own virtual accounts. Flutterwave is a documented fallback, not integrated until needed.
- Checkout is created server-side with an amount and a reference derived from the credit pack, never from a client-supplied price.
- Credits are granted **only** by a signature-verified webhook, idempotent on the Paystack reference. The redirect back to the app never grants credits.
- Failed or abandoned payments leave no ledger row; a stale pending row expires after 24 hours.
- Refunds are credit reversals, not cash, except where required by Paystack dispute rules. Chargeback evidence pack: OTP record, generation timestamps, delivered DOCX hash.

---

## 6. FX and price review

Revenue is naira; model and infrastructure costs are dollars. At ₦1,500/$ the margins above hold. A move beyond **₦1,700/$** or **₦1,300/$** triggers a price review, not a silent margin cut.

Cadence: prices reviewed quarterly, on the first Monday of Jan/Apr/Jul/Oct. Any change is recorded as a dated note in this document and, if it changes the offer structure, as an amendment here plus an update to `Project_Status.md` — never by quietly editing the table.

---

## 7. Open questions for the owner

1. Is ₦2,500/chapter the right trial price, or should the first 50 customers get ₦1,500 to accelerate proof?
2. Should desks be allowed to hide the ScholarOS name entirely (full white-label, custom domain later), or keep a "Powered by" line for referral?
3. Do we charge desks the ₦45,000 monthly even in their off-season, or offer a 3-month "season pass" at ₦110,000?
