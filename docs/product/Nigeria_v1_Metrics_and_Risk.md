# Nigeria v1 — Metrics and Risk

**Status:** Proposed — awaiting project-owner approval
**Date:** 2026-11-30
**Related:** [Pricing](Nigeria_v1_Pricing_and_Unit_Economics.md), [Go To Market](Nigeria_v1_Go_To_Market.md), [Build Plan](Nigeria_v1_Build_Plan.md)

The business is steered on these numbers, weekly. If a week produces no number, the week produced nothing.

---

## 1. The six metrics

| # | Metric | Definition | Target by month 3 of selling (not building) | Source of truth |
| --- | --- | --- | --- | --- |
| 1 | **Paid conversion** | Paying students ÷ free-outline users, 30-day cohort | ≥ 25% | `credit_ledger` + outline events |
| 2 | **CAC by channel** | Channel spend ÷ paying accounts attributed to it | ≤ ₦2,000 student, ≤ ₦10,000 desk | Spend sheet + agent codes |
| 3 | **Chapters per paying student** | Total chapters ÷ paying students | ≥ 2.1 | `credit_ledger` reasons |
| 4 | **Cost per chapter** | Model + infrastructure cost ÷ chapters generated | ≤ ₦150 (hard ceiling ₦300) | `usage_ledger` naira cost |
| 5 | **Regeneration rate** | Regenerations ÷ chapters generated | ≤ 15% | ledger reasons |
| 6 | **Desk retention at month 2** | Desks still paying in month 2 ÷ desks that started | ≥ 60% | billing |

Supporting numbers worth watching but not steering on: refund rate (target < 5%), average time to first DOCX, WhatsApp-to-web mix, sources uploaded per project (a proxy for whether grounding is understood).

The agent commission fits inside these ceilings: 15% of a first payment is ₦1,125 on the ₦7,500 pack and ₦9,000 on a ₦60,000 desk plan, so the student and desk ceilings above are not breached by the channel that spends them.

---

## 2. Instrumentation required

- Every generation writes a ledger row with: action, credits charged, estimated naira cost, provider, model, latency, success/failure.
- Every payment writes an immutable `payment` row with the Paystack reference and status.
- Every student account records acquisition channel (agent code, desk code, UTM, organic) at signup — no retro-fitting attribution later.
- A weekly export script (or SQL view) produces the six metrics; the numbers go into §4 below.

Without #1 and #3, the pricing cannot be defended; without acquisition attribution, the channel decision is guesswork.

---

## 3. Kill / pivot rule

**Day 0 is the first paid pilot, not the day the build starts.** The build (Build Plan Slices 1–6) and the free-confirmation gate must finish first; a clock that expires during the build measures scaffolding, not the market. If the first paid pilot lands in calendar week 6, day 60 is around calendar week 14.

> **At day 60, with ≤ ₦600,000 total marketing spend: if there are fewer than 10 paying desks and fewer than 60 paying students, stop building features and fix the offer or the price.**

This is a viability test, not a cap. No price or plan limit is imposed on desks, credits, seats or students, and the founding window runs to 2027-06-30 — but the day-60 number still has to be met, because no desk cap means scale has to come from somewhere real.

What "fix" means, in order:
1. Re-interview 5 desks that did not convert and 5 students who used the free tool but did not pay. Record the exact objection.
2. Test one price change and one offer change (e.g. ₦1,500 first chapter, or a ₦5,000 "Chapter 1 + references + format" entry pack).
3. If two iterations fail, the market is telling you the product is a feature of a writer's workflow rather than a standalone purchase — then the desk-only model (white-label for centres, no direct student sales) is the fallback, because desks demonstrably pay for throughput.

Do not extend the deadline; do not add a twelfth channel; do not "improve the AI" as a substitute for a pricing answer.

---

## 4. Weekly review template (one page, 20 minutes)

```
Week:                Date:
Spend: ₦             Revenue: ₦
Paying students:     Paying desks:
Chapters generated:  Cost per chapter: ₦
Conversion:   %      Regeneration:      %
CAC — desks: ₦       CAC — students: ₦

Top channel this week:
Worst channel this week:
Biggest objection heard (verbatim):
One thing to change next week:
Decision needed from owner:
```

Rules for the meeting with yourself: no metric is "roughly" anything; if a number is unavailable, that is the finding. Any channel that cannot show a paying customer in 30 days is paused, not "given more time".

---

## 5. Risk register

| Risk | Likelihood | Impact | Mitigation | Owner |
| --- | --- | --- | --- | --- |
| **Academic-integrity backlash** (regulator, university ban, press) | Medium | Severe — brand, processor access | Positioning as structure/references/formatting; authorship attestation; no detector-evasion features; provenance page on every export; refuse requests to write whole projects unattended at desk scale | Founder |
| **Payment fraud / chargebacks** | Medium | Medium — cash loss, processor penalty | OTP on signup; first purchase capped (₦15,000); deliverable hash + timestamps retained as dispute evidence; block duplicate phone/device patterns | Founder + billing module |
| **Paystack restriction or outage** | Low–Medium | Severe — no revenue | Keep Flutterwave as a documented fallback; no wallet balances held on-platform beyond credits; daily reconciliation | Founder |
| **FX movement** (₦/USD) | High | Medium — margin | Naira pricing reviewed quarterly at ₦1,700/₦1,300 triggers; cost ceiling enforced per action; premium models gated behind credit price | Founder |
| **Model cost blowout** (long inputs, retries, abuse) | Medium | High — negative margin | Slice 1 budgets; per-action pre-flight check; per-account daily ceiling; no unlimited tier | Engineering |
| **Single-founder operations** (illness, travel, exam season) | High | Medium | WhatsApp-first canned support; runbook for restore/rotate/disable; no manual credits by hand — admin actions only through the ledger | Founder |
| **Data loss** (Neon incident, bad migration) | Low | Severe | Daily backups; one restore rehearsal per quarter; migrations run via `release_command` only (ADR-014) | Engineering |
| **Cross-desk data leak** (RLS predicate bug) | Low | Severe — trust-ending | Cross-desk isolation tests against real Postgres in CI; policy review at every migration; no `BYPASSRLS` role in app code | Engineering |
| **Provider outage / rate limit** | Medium | Medium | Existing failover provider + per-key rate limiter; queue retries; user-visible status instead of silent failure | Engineering |
| **Template/guide error ships a wrong format** | Medium | Medium — refunds, reputation | Guide preview before payment; golden-file DOCX tests per seeded guide; desk feedback loop | Engineering |
| **Scope creep back to institutional features** | High | Medium — focus loss | ADR-015 decision 1–6; this document's kill rule; anything not tied to a metric is deferred by default | Founder |

---

## 6. What "good" looks like at month 6

- 25 paying desks, 400 paying students cumulative, ₦1.5–2.5M monthly revenue, cost per chapter ≤ ₦150, CAC ≤ ₦1,500 blended. At ₦60,000 a desk, 25 desks are ₦1.5M on their own, so hitting the bottom of the range depends on the desk mix rather than on volume of students. There is no cap above the range: a hundred desks is ₦6M a month and nothing in the price sheet stops it — only writer capacity and sales do.
- Two channels producing reliably (desks and one organic channel), one being tested.
- The desk channel is at least 40% of revenue, because it is the only one that does not require daily content production.
- If those hold, the next decision is expansion (Ghana, Kenya, Philippines) or depth (institutional compliance reporting) — with the same engine, and with evidence instead of a hunch.
