# ADR-015: Desk Tenancy, Commerce, and Nigeria-First Pricing

**Status:** Proposed (2026-11-30) — not yet accepted; implementation is gated on project-owner approval of the six `docs/product/Nigeria_v1_*` documents and this ADR.

**Date:** 2026-11-30

**Author:** Lead AI Software Engineer

**Governance Framework:** Engineering Governance Framework v2.0

**Supersedes:** SRS Chapter 10 requirements **MVP-029** and **MVP-030** (exactly one Agent per user, no second Agent, no repointing) — narrowed, not deleted: the constraint continues to apply to self-serve student accounts, and is lifted only for accounts operating inside a Desk. It also supersedes ADR-009's Future Considerations note that multiple Agents are "a future, monetization-gated capability" by specifying the mechanism. ADR-011 (self-service registration) and ADR-013 (Postgres/RLS isolation) are extended, not reversed. ADRs 001–014 are otherwise left untouched.

---

## Status

**Proposed.** This ADR is written before any code, per the ordering lesson ADR-012 and ADR-013 record. Nothing in `backend/` or `frontend/` changes until the accompanying product documents are approved.

---

## Context

The product was built as a single-user personal MVP: one authenticated user, one Agent, one permanent research project, no payment path (SRS Ch.10 §3.11; ADR-009). ADR-011 opened it to real multi-user registration, and ADR-013/014 put it on Postgres/Neon with RLS and two Fly machines — so the *safety* and *deployment* foundations for a commercial product now exist, but the *commercial structure* does not.

Two facts about the target market force the change:

1. **The buyer is not the institution.** In Nigeria — the first market, where the codebase already carries an institution-specific guide (`FELC UNIMAS` is Malaysian, which is itself evidence the template mechanism generalises but the content is wrong) — supervisors and departments do not purchase software for final-year projects. Public-university procurement is slow and budget-constrained; TETFund research lines are grant-based, not per-seat.
2. **Money already moves in this market, to informal suppliers.** Project centres, cyber cafés and freelance writers charge students ₦50,000–100,000 per project (₦3,500–5,000/chapter at the low end; a published 2026 package price of ₦29,500 for five chapters). They are the actual competitors, and they are slow, inconsistent, and capacity-limited.

The engine built here — grounded drafting over the user's own sources, guide-conformant structure, DOI-verified references, style preservation, per-user RLS isolation — is a throughput and consistency advantage for exactly those suppliers, and a cheaper, faster option for students who would otherwise hire one.

A third fact constrains the design: **the product must be prepaid and credit-based.** Final-year demand is seasonal (peak Feb–May, Sep–Nov), students and desks pay in cash/transfer/USSD rather than by card subscription, and an unlimited usage tier would put unmetered model spend against a naira price with dollar costs (see `Nigeria_v1_Pricing_and_Unit_Economics.md` §3).

---

## Problem

What is the smallest structural change that (a) lets one paying account operate many student projects, (b) lets money be collected before compute is spent, (c) keeps the existing per-tenant isolation guarantees intact, and (d) does not commit the product to an institutional sales motion it cannot execute?

---

## Non-Functional Requirements

- **Isolation:** no desk may read another desk's or user's projects; enforcement at the database (RLS), not only in application code, matching ADR-013 Decision 3.
- **Money correctness:** credits are granted only by a signature-verified, idempotent payment webhook; no client-supplied amount or balance is trusted.
- **Cost bound:** no AI call may exceed the credit value attached to the action; the guard stays a single checkpoint (`app/ai/usage_guard.py`).
- **Reversibility:** the one-Agent-per-user rule must remain enforceable for student accounts, so lifting it must be conditional (`desk_id IS NULL`), not a deletion.
- **Migration safety:** existing accounts, agents, projects and documents must be adoptable into a desk without data rewrite; existing tests must continue to pass unmodified where behaviour is unchanged.
- **No new deployable unit:** desk, billing, guide and export are modules inside the existing monolith (ADR-003), shipped on the existing two-machine Fly deployment (ADR-014).

---

## Decision

1. **Introduce a `Desk` aggregate** that owns many Agents/Projects, with `owner` and `writer` roles and a shared prepaid credit pool. The one-Agent-per-user rule continues to hold for accounts outside a desk. This satisfies the desk channel without abandoning ADR-009's invariant for the self-serve product.

2. **Introduce prepaid credits and Paystack as the only payment path in v1.** A `credit_account` (user or desk), an append-only `credit_ledger`, and a `payment` table keyed by a unique Paystack reference. Checkout amounts come from a server-side price table. Credits are granted only from a verified webhook, and `AiUsageGuard.check` gains a pre-flight credit check so unfunded work is refused before any provider call.

3. **Adopt Nigeria-first pricing as a product decision, not a marketing one:** ₦2,500/₦3,500 per chapter, ₦15,000/₦25,000 project packs, ₦45,000/month desk plan with 30 project credits, add-on prices for verified references, defence pack and reformatting. Prices are naira-denominated and reviewed quarterly against the USD cost base, with a recorded review cadence rather than silent drift.

4. **Make department guides data, not code.** The hard-coded FELC template becomes a seeded, importable `GuideDefinition`, because the moat is institutional formatting knowledge and the desks, not the engineers, are its source.

5. **Require export as part of the paid product.** A purchase is not complete until a DOCX that opens correctly in Word and prints to A4 is delivered, with a provenance page listing sources and their verification status.

6. **Keep the integrity boundary explicit in the decision record:** no detector-evasion features, no fabricated or unverified citations presented as verified, and an authorship attestation before the first paid generation. This is a commercial constraint as much as an ethical one — it is what keeps payment processors and regulators out of the business.

---

## Alternatives considered and rejected

| Alternative | Why rejected |
| --- | --- |
| **Sell to universities/departments first** | The buyer does not purchase at this scale in the target market; the sales cycle is 3–6 months and grant-dependent. Kept as a later, grant-funded possibility, not the wedge. |
| **Consumer subscription only ($/₦ per month, unlimited)** | Seasonal demand, cash-flow mismatch, and unbounded model cost against a naira price. Credits align revenue with compute. |
| **Freemium with unlimited free generation** | Destroys margin at ₦2,500 price points and attracts the highest-cost users first. The free hook is an outline, not a chapter. |
| **Keep one Agent per user and sell only add-ons** | Leaves the highest-value channel (desks running 10–40 projects) unservable, and caps revenue per account at a single project. |
| **Build a separate desk product/service** | Duplicates auth, RLS, generation and export; contradicts ADR-003 and ADR-014's single deployable unit. |
| **Bill per token to users** | Incomprehensible in this market and exposes cost structure; credits are the unit of sale, tokens remain an internal measure. |

---

## Consequences

**Positive**
- One codebase and one deployment serve both channels; marginal cost of a desk is storage and support, not architecture.
- Revenue is collected before compute is spent, which is the only way a naira-priced product survives FX movement.
- The desk channel supplies distribution the product cannot buy: each desk brings 10–40 students and markets on its own account.
- Export + verified references make the product's value legible to the person who actually judges the work (the supervisor), without making them a customer.

**Negative**
- More surface area for security: desk-scoped RLS, webhook verification, credit tampering. Each requires its own tests, and RLS must be exercised against real Postgres.
- Two pricing motions (student, desk) and two front doors (web, WhatsApp) to support with a single operator.
- The product sits adjacent to an academically questionable market; the integrity boundary limits conversion among buyers who want the work done *for* them, and can cost revenue.
- Supporting a Nigerian payment processor and WhatsApp API adds operational dependencies that the current system does not have.

**Neutral**
- The one-Agent invariant survives in a narrower form, so ADR-009's reasoning is not invalidated, only scoped.
- The SRS remains authoritative for requirements; this ADR records a dated, reasoned exception rather than a rewrite, and `Traceability_Index.md` links both.

---

## What would reverse this decision

- Fewer than 5 of 10 interviewed desks willing to pay ₦10,000 for a pilot, **and** fewer than 60 paying students in 60 days at ₦2,500/chapter (the kill rule in `Nigeria_v1_Metrics_and_Risk.md`): the pricing premise is wrong and the commerce layer should be re-scoped before more is built on it.
- Paystack rejecting the merchant category, or WhatsApp Business API access denied: the channels would have to change, and this ADR would be superseded rather than quietly adjusted.
- A regulator or major institution treating guided drafting as misconduct: the integrity boundary would need to move further toward verification-only, which changes the offer but not the tenancy decision.

---

## Compliance

- No AI call bypasses `app/ai/usage_guard.py`; the credit check is added to the same checkpoint rather than beside it.
- No price is accepted from a client; the price table is server-side and versioned.
- No credit is granted outside a verified webhook transaction with a unique external reference.
- RLS policies are extended, not weakened: cross-user isolation tests remain, and cross-desk isolation tests are added before desk tenancy ships.
- Frozen ADRs 001–014 and SRS Chapters 1–9 are unmodified; the only requirement text affected is MVP-029/030, which this ADR narrows in a dated record.

---

## References

- [Product Brief](../product/Nigeria_v1_Product_Brief.md)
- [Pricing and Unit Economics](../product/Nigeria_v1_Pricing_and_Unit_Economics.md)
- [Architecture Deltas](../product/Nigeria_v1_Architecture_Deltas.md)
- [Build Plan](../product/Nigeria_v1_Build_Plan.md)
- [Go To Market](../product/Nigeria_v1_Go_To_Market.md)
- [Metrics and Risk](../product/Nigeria_v1_Metrics_and_Risk.md)
- ADR-002 (provider abstraction), ADR-004 (storage), ADR-006 (async executor), ADR-009 (Agent/Project model), ADR-011 (registration), ADR-013 (Postgres/RLS), ADR-014 (multi-machine)
- SRS Chapter 10 §3.11 (MVP-029, MVP-030), Chapter 11 §3 (roadmap phases)
