"""
Decision orchestration helpers for Loans24 underwriting.

Stage 1 hard gates decide whether scoring may proceed. Stage 2 agents produce
independent scores and findings. This module combines those outputs into the
final routing decision and audit-friendly summary.
"""

from __future__ import annotations


WEIGHTS = {
    "cash_flow": 0.35,
    "obligation": 0.30,
    "income_stability": 0.20,
    "bureau": 0.15,
}


def calculate_confidence(agent_results: list) -> float:
    """Return weighted confidence from agent score dicts."""
    confidence = 0.0

    for result in agent_results:
        agent = result.get("agent")
        score = float(result.get("score", 0.0))
        confidence += score * WEIGHTS.get(agent, 0.0)

    return round(confidence, 2)


def route_decision(confidence: float, borrower: dict, agent_results: list) -> dict:
    if confidence > 0.90:
        decision = "INSTANT_APPROVAL"
        recommended_action = "disburse_immediately"
        escalate_to_human = False

    elif confidence >= 0.70:
        decision = "CONDITIONAL_APPROVAL"
        recommended_action = "request_freelance_contract"
        escalate_to_human = False

    else:
        decision = "HUMAN_REVIEW"
        recommended_action = "route_to_underwriter_with_ai_brief"
        escalate_to_human = True

    return {
        "decision": decision,
        "recommended_action": recommended_action,
        "escalate_to_human": escalate_to_human,
    }


def extract_flags_and_signals(agent_results: list, borrower: dict) -> tuple:
    risk_flags = []
    positive_signals = []
    by_agent = _agent_lookup(agent_results)

    bureau = by_agent.get("bureau", {})
    cibil_score = bureau.get("cibil_score")
    if cibil_score is not None and cibil_score < 650:
        risk_flags.append(f"cibil_{cibil_score}_below_standard_threshold")

    if bureau.get("delinquency_count", 0) > 0 and bureau.get("delinquency_status") == "resolved":
        months_ago = bureau.get("most_recent_delinquency_months_ago")
        risk_flags.append(f"single_delinquency_{months_ago}mo_resolved")

    obligation = by_agent.get("obligation", {})
    if obligation.get("undisclosed_obligations_detected"):
        risk_flags.append("undisclosed_obligations_detected")

    verified_dti = float(obligation.get("verified_dti_pct") or 0.0)
    if verified_dti > 40.0:
        risk_flags.append("high_verified_dti")

    cash_flow = by_agent.get("cash_flow", {})
    avg_income = float(cash_flow.get("avg_monthly_income_inr") or 0.0)
    if avg_income > 40_000.0:
        positive_signals.append(f"stable_income_{int(avg_income // 1000)}k_per_month")

    distinct_sources = int(cash_flow.get("distinct_sources") or 0)
    if distinct_sources >= 3:
        positive_signals.append(f"{distinct_sources}_identified_recurring_clients")

    income_stability = by_agent.get("income_stability", {})
    income_trend = income_stability.get("income_trend")
    if income_trend == "growing":
        positive_signals.append("income_trend_growing")
    if income_trend == "stable":
        positive_signals.append("income_trend_stable")
    if not income_stability.get("balance_stress_detected", False):
        positive_signals.append("healthy_balance_behaviour")

    if not obligation.get("undisclosed_obligations_detected", False):
        positive_signals.append("no_undisclosed_emi_obligations_detected")
    positive_signals.append(f"verified_dti_{round(verified_dti, 2)}pct")

    return risk_flags, positive_signals


def generate_reasoning_summary(
    gates: dict,
    agent_results: list,
    confidence: float,
    decision: str,
    borrower: dict,
) -> str:
    by_agent = _agent_lookup(agent_results)

    bureau = by_agent.get("bureau", {})
    bureau_score = bureau.get("cibil_score", borrower.get("cibil_score"))
    delinquency_detail = _delinquency_detail(bureau)

    cash_flow = by_agent.get("cash_flow", {})
    avg_income_k = round(float(cash_flow.get("avg_monthly_income_inr") or 0.0) / 1000.0, 1)
    distinct_sources = int(cash_flow.get("distinct_sources") or 0)
    months_used = _distinct_transaction_months(borrower)

    obligation = by_agent.get("obligation", {})
    undisclosed_text = (
        "undisclosed"
        if obligation.get("undisclosed_obligations_detected")
        else "no undisclosed"
    )
    verified_dti = round(float(obligation.get("verified_dti_pct") or 0.0), 2)

    gate_sentence = (
        "Stage 1 gates: all passed."
        if gates.get("all_passed")
        else f"Stage 1 gates: failed at {gates.get('failed_gate')}."
    )
    bureau_sentence = (
        f"Bureau score {bureau_score} treated as signal: {delinquency_detail}."
    )
    cash_flow_sentence = (
        f"Cash Flow Agent: stable income {avg_income_k}k/mo from "
        f"{distinct_sources} identified clients over {months_used} months."
    )
    obligation_sentence = (
        f"Obligation Agent: {undisclosed_text} EMIs, verified DTI {verified_dti}%."
    )
    decision_sentence = (
        f"Confidence {confidence}. {decision}. Compliance log retained for RBI audit."
    )

    return " ".join(
        [
            gate_sentence,
            bureau_sentence,
            cash_flow_sentence,
            obligation_sentence,
            decision_sentence,
        ]
    )


def build_final_output(
    borrower: dict,
    gates: dict,
    agent_results: list,
    confidence: float,
    decision_dict: dict,
    risk_flags: list,
    positive_signals: list,
    reasoning: str,
) -> dict:
    return {
        "borrower_id": borrower["borrower_id"],
        "stage_1_gates": _stage_1_gate_results(gates),
        "stage_2_scores": {
            result["agent"]: result["score"] for result in agent_results
        },
        "agent_weights": WEIGHTS,
        "confidence_score": confidence,
        "decision": decision_dict["decision"],
        "risk_flags": risk_flags,
        "positive_signals": positive_signals,
        "recommended_action": decision_dict["recommended_action"],
        "escalate_to_human": decision_dict["escalate_to_human"],
        "aa_months_used": _distinct_transaction_months(borrower),
        "reasoning_summary": reasoning,
    }


def _agent_lookup(agent_results: list) -> dict:
    return {result.get("agent"): result for result in agent_results}


def _stage_1_gate_results(gates: dict) -> dict:
    return {
        gate_result["gate"]: gate_result["result"]
        for gate_result in gates.get("gates", [])
    }


def _distinct_transaction_months(borrower: dict) -> int:
    months = {
        str(txn.get("date", ""))[:7]
        for txn in borrower.get("transactions", [])
        if isinstance(txn, dict) and txn.get("date")
    }
    return len(months)


def _delinquency_detail(bureau_result: dict) -> str:
    count = int(bureau_result.get("delinquency_count") or 0)
    status = bureau_result.get("delinquency_status")
    months_ago = bureau_result.get("most_recent_delinquency_months_ago")

    if count == 0:
        return "no delinquencies reported"

    if status == "resolved" and months_ago is not None:
        return f"single delinquency {months_ago} months ago resolved"

    if status:
        return f"{count} delinquency record(s), latest status {status}"

    return f"{count} delinquency record(s) present"
