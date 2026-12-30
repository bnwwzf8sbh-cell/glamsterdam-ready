# Glamsterdam readiness: service offer (draft)

> **PROPOSED PRICING: for the owner to confirm. Nothing here has been offered to anyone.**

Activation is 26 Jan 2027 14:40:23 GMT. Audits are most useful before then, so the proposed offer runs until activation, with post-fork retests afterwards.

| Tier | Proposed price | What's included |
|---|---|---|
| Quick Scan | Free | Paste Solidity source in the browser; it is scanned locally and never uploaded; Mainnet address check: bytecode heuristics and a deployment estimate; Risk flags with the measured before/after number behind each one. Not included: No measured replay of your transactions |
| Audit Starter | $490 per contract | 1 contract, up to 10 sample transactions; Replayed before and after the fork on official Besu 26.12.1; HTML + Markdown report with risk flags and fixes; Delivery in 3 business days (proposed). Not included: No retest |
| Audit Standard | $1,450 per engagement | Up to 5 contracts, up to 40 sample transactions; Everything in Starter; Optimization recommendations tied to each finding; One retest after your fixes; Delivery in 5 business days (proposed) |
| Audit Extended | $3,900 per protocol | Up to 15 contracts, up to 120 sample transactions; Everything in Standard; Deployment plan for any contracts still to ship; 60-minute walkthrough call; Two retests |
| Readiness API | Pay per call | Free: countdown, mainnet readiness snapshot, measured gas table; Source audit: 500 sats or $0.50 per call (proposed); Bytecode or address check: 300 sats or $0.30 per call (proposed); Deployment estimate: 50 sats or $0.05 per call (proposed); L402 (Lightning) or x402 payment, no account needed. Not included: Payments run in test mode only until the owner connects a real payment rail |
| Optimization work | From $120 per hour, or fixed quote | Implementing the fixes an audit finds: slot packing, clones, removing fixed gas; Re-measured on a post-fork network. Not included: Changes to deployed contracts need the client's own deployment and review process |

## Limits to state on every quote

- A gas impact audit is not a security audit and does not certify a contract as safe.
- Measurements use Besu's implementation of the Amsterdam rules on a private network; other clients were not tested.
- No mainnet transactions are sent on a client's behalf.

## Coming later

- Approval-gated vault (operator proposes, separate approver approves, optional P-256 approval): not offered until it has an independent security audit. No deposits.

## Before this offer goes out

- Owner confirms or changes every price and delivery time above.
- A contact channel is chosen (the site shows a placeholder, with no form).
- Real payment rails are connected for the API (the existing L402 service, or an x402 receiving address), or the API stays free.
- Terms of service and a liability disclaimer are written.
- No customers, testimonials, partnerships or audit credentials are claimed anywhere; keep it that way until they exist.

## Pitch (draft text)

Glamsterdam activates on Ethereum mainnet on 26 Jan 2027. On official Besu 26.12.1 we measured deployments costing 5.7 to 7 times more, a new storage slot going from 43,814 to 125,734 gas, and a call with a hardcoded 60,000 gas budget that worked before the fork and reverted after it. We replay your own transactions before and after the fork and tell you what breaks, what gets more expensive, and what to change.
