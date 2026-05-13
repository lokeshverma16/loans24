import argparse
import json
import time
from stage1_gates import run_all_gates
from stage2_agents import CashFlowAgent, BureauAgent, \
    IncomeStabilityAgent, ObligationAgent
from orchestrator import (calculate_confidence, route_decision,
    extract_flags_and_signals, generate_reasoning_summary,
    build_final_output)


def parse_args():
    parser = argparse.ArgumentParser(
        description="Run Loans24 contextual underwriting for a borrower profile."
    )
    parser.add_argument(
        "--profile",
        default="borrower_profile.json",
        help="Path to borrower profile JSON (default: borrower_profile.json)",
    )
    return parser.parse_args()


def main():
    args = parse_args()

    print("\n" + "="*55)
    print("  LOANS24 — AI Contextual Underwriting Engine")
    print("="*55 + "\n")

    # Load borrower
    with open(args.profile) as f:
        borrower = json.load(f)

    print(f"Processing: {borrower['name']} | "
          f"CIBIL: {borrower['cibil_score']} | "
          f"Requested: ₹{borrower['requested_loan_inr']:,}\n")

    # Stage 1
    print("── STAGE 1: HARD GATES ──────────────────────────────")
    gate_results = run_all_gates(borrower)

    if not gate_results["all_passed"]:
        print(f"\n✗ Application stopped at gate: "
              f"{gate_results['failed_gate']}")
        print(f"  Reason: {gate_results['reason']}")
        print("\nNo scoring will run. Application cannot proceed.")
        return

    print("\n✓ All gates passed. Proceeding to scoring.\n")
    time.sleep(0.5)

    # Stage 2
    print("── STAGE 2: PARALLEL SCORING AGENTS ────────────────")

    cf_agent = CashFlowAgent()
    cf_result = cf_agent.score(borrower)
    print(f"  Cash Flow Agent      → {cf_result['score']:.2f}")

    bureau_agent = BureauAgent()
    bureau_result = bureau_agent.score(borrower)
    print(f"  Bureau Agent         → {bureau_result['score']:.2f}")

    stability_agent = IncomeStabilityAgent()
    stability_result = stability_agent.score(borrower)
    print(f"  Income Stability     → {stability_result['score']:.2f}")

    obligation_agent = ObligationAgent()
    obligation_result = obligation_agent.score(borrower, cf_result)
    print(f"  Obligation Agent     → {obligation_result['score']:.2f}")

    agent_results = [cf_result, bureau_result,
                     stability_result, obligation_result]

    time.sleep(0.5)

    # Orchestrator
    print("\n── DECISION ORCHESTRATOR ────────────────────────────")
    confidence = calculate_confidence(agent_results)
    print(f"  Weighted confidence score: {confidence}")

    decision_dict = route_decision(confidence, borrower, agent_results)
    risk_flags, positive_signals = extract_flags_and_signals(
        agent_results, borrower)
    reasoning = generate_reasoning_summary(
        gate_results, agent_results, confidence,
        decision_dict["decision"], borrower)

    final_output = build_final_output(
        borrower, gate_results, agent_results, confidence,
        decision_dict, risk_flags, positive_signals, reasoning)

    print("\n" + "="*55)
    print("  FINAL DECISION OUTPUT")
    print("="*55)
    print(json.dumps(final_output, indent=2))

    # Save output
    with open("decision_output.json", "w") as f:
        json.dump(final_output, f, indent=2)
    print("\n✓ Output saved to decision_output.json")


if __name__ == "__main__":
    main()
