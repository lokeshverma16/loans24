# Loans24 — AI Contextual Underwriting Engine

## What this is
A CLI prototype demonstrating a two-stage underwriting architecture
that solves the thin-file borrower rejection problem in Indian digital
lending.

**The problem:** Arjun has CIBIL 628, ₹54,000/month stable freelance
income from 3 clients for 14 months. Current systems reject him at
the bureau gate. He is not a bad borrower. The system is a bad reader.

**The fix:** Move bureau score from a hard gate to a weighted signal.
Build agents that read what CIBIL cannot.

This is intentionally a terminal-only Python project. There is no Flask,
FastAPI, frontend, database, or external service call. The purpose is to
show the underwriting logic clearly: hard gates first, then explainable
weighted signals, then a decision object that can be audited.

## Architecture

**Stage 1 — Hard Gates (sequential)**
Legal and fraud questions. Binary pass/fail. No score compensates.
- Eligibility check
- KYC (Aadhaar eKYC)
- Fraud screen

If any stage 1 gate fails, the application stops immediately. No scoring
runs because KYC, eligibility, and fraud checks are not credit signals.

**Stage 2 — Parallel Scoring Agents**
Credit question. Weighted signals. Explainable output.
- Cash Flow Agent (35%) — verified income from AA transactions
- Obligation Agent (30%) — verified DTI including undisclosed EMIs
- Income Stability Agent (20%) — source consistency, trend, balance
- Bureau Agent (15%) — CIBIL as one signal, not the only gate

The agents are deterministic Python classes. They read
`borrower_profile.json`, return a score between 0.0 and 1.0, and attach
findings that explain the score.

**Decision Orchestrator**
The orchestrator combines agent scores using fixed weights:

- Cash Flow: 35%
- Obligation: 30%
- Income Stability: 20%
- Bureau: 15%

It then routes the case to instant approval, conditional approval, or
human review based on the weighted confidence score.

## How to run

From the project directory:

python main.py

No dependencies except Python 3.10+ standard library.

The CLI prints the gate results, each agent score, the weighted confidence
score, and the final JSON decision. It also writes the final result to
`decision_output.json`.

## Output
Structured JSON decision with confidence score, risk flags,
positive signals, and a reasoning_summary field for RBI compliance.

Example output fields:

- `borrower_id`
- `stage_1_gates`
- `stage_2_scores`
- `agent_weights`
- `confidence_score`
- `decision`
- `risk_flags`
- `positive_signals`
- `recommended_action`
- `escalate_to_human`
- `aa_months_used`
- `reasoning_summary`

## Project layout

| File | Purpose |
|------|---------|
| `borrower_profile.json` | Mock borrower profile and 14 months of AA-style transactions |
| `stage1_gates.py` | Sequential hard gates: eligibility, KYC, fraud |
| `stage2_agents.py` | Four scoring agents for cash flow, bureau, stability, obligations |
| `orchestrator.py` | Confidence calculation, routing, flags, summary, final output |
| `main.py` | Terminal CLI entrypoint |
| `README.md` | Project overview |

## Key design decisions
- KYC is a hard gate, not a scored signal
- Bureau score contributes 15%, not 100%
- AA pull: 14 months, not 8 years
- Every decision produces an explainable audit trail
- The model does not hide behind a single score; it exposes risk flags
  and positive signals separately
- The borrower can pass despite a weak bureau score if verified cash flow
  and obligations support repayment

## Extending the prototype

Add new borrower fields to `borrower_profile.json`, then update the
relevant gate or agent. For example, GST filings could improve income
verification, device fingerprinting could strengthen fraud screening, and
bank statement categories could make obligation detection more accurate.

This is a demo underwriting engine, not production credit policy or legal
advice. Real deployments would require live KYC integrations, RBI-aligned
policy controls, model monitoring, audit storage, consent handling, and
manual review operations.
