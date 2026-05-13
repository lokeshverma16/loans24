"""
Stage 1 hard gates for the Loans24 underwriting CLI.

These gates are binary pass/fail checks. If any gate fails, the application
must stop before scoring or agentic underwriting runs. KYC is a legal
requirement in this demo, not a credit signal.
"""

from __future__ import annotations


INDIAN_CITIES = {
    "ahmedabad",
    "bengaluru",
    "bangalore",
    "chandigarh",
    "chennai",
    "delhi",
    "gurugram",
    "gurgaon",
    "hyderabad",
    "jaipur",
    "kolkata",
    "lucknow",
    "mumbai",
    "noida",
    "pune",
}


def _result(gate: str, passed: bool, reason: str) -> dict:
    return {"gate": gate, "result": "PASS" if passed else "FAIL", "reason": reason}


def check_eligibility(borrower: dict) -> dict:
    """Check age and city eligibility."""
    age = borrower.get("age")
    city = borrower.get("city")

    if not isinstance(age, int):
        return _result("eligibility", False, "age is missing or not an integer")

    if not 18 <= age <= 63:
        return _result("eligibility", False, "age must be between 18 and 63")

    if not isinstance(city, str) or not city.strip():
        return _result("eligibility", False, "city is missing")

    normalized_city = city.strip().lower()
    if normalized_city not in INDIAN_CITIES:
        return _result("eligibility", False, f"{city} is not in the supported Indian city list")

    return _result("eligibility", True, "borrower age and city meet eligibility requirements")


def check_kyc(borrower: dict) -> dict:
    """Mock KYC check."""
    required_fields = ("name", "age", "city")
    missing = [field for field in required_fields if borrower.get(field) in (None, "")]

    if missing:
        return _result("kyc", False, f"missing required KYC fields: {', '.join(missing)}")

    return _result(
        "kyc",
        True,
        "mock Aadhaar eKYC passed; production flow would call the Aadhaar API",
    )


def check_fraud(borrower: dict) -> dict:
    """Mock fraud screen."""
    score = borrower.get("cibil_score")

    if score is None:
        return _result("fraud_screen", False, "cibil_score is missing")

    try:
        cibil_score = int(score)
    except (TypeError, ValueError):
        return _result("fraud_screen", False, "cibil_score must be numeric")

    # In production this calls device fingerprint + identity velocity APIs.
    if cibil_score <= 300:
        return _result("fraud_screen", False, "cibil_score at or below 300 is a known fraud signal in this mock")

    return _result("fraud_screen", True, "mock fraud screen passed")


def run_all_gates(borrower: dict) -> dict:
    """Run hard gates in sequence and stop immediately on first failure."""
    gate_results: list[dict] = []

    for gate_check in (check_eligibility, check_kyc, check_fraud):
        result = gate_check(borrower)
        gate_results.append(result)

        icon = "✓" if result["result"] == "PASS" else "X"
        print(f"{icon} {result['gate']}: {result['result']} - {result['reason']}")

        if result["result"] == "FAIL":
            return {
                "all_passed": False,
                "failed_gate": result["gate"],
                "reason": result["reason"],
                "gates": gate_results,
            }

    return {"all_passed": True, "gates": gate_results}
