"""
Stage 2 deterministic underwriting agents.

Each agent reads borrower profile data and returns a score from 0.0 to 1.0
plus its own findings. These agents are logically independent; orchestration
can call them in the same block after stage 1 hard gates pass.
"""

from __future__ import annotations

from collections import defaultdict
from statistics import mean
from typing import Any


def _clamp(value: float, low: float = 0.0, high: float = 1.0) -> float:
    return max(low, min(high, value))


def _transactions(borrower: dict, tx_type: str | None = None) -> list[dict]:
    txns = borrower.get("transactions", [])
    if not isinstance(txns, list):
        return []

    if tx_type is None:
        return [txn for txn in txns if isinstance(txn, dict)]

    return [
        txn
        for txn in txns
        if isinstance(txn, dict) and str(txn.get("type", "")).lower() == tx_type
    ]


def _amount(txn: dict) -> float:
    try:
        return float(txn.get("amount", 0.0))
    except (TypeError, ValueError):
        return 0.0


def _month_key(txn: dict) -> str:
    return str(txn.get("date", ""))[:7]


def _monthly_sums(txns: list[dict]) -> dict[str, float]:
    grouped: dict[str, float] = defaultdict(float)
    for txn in txns:
        month = _month_key(txn)
        if month:
            grouped[month] += _amount(txn)
    return dict(grouped)


def _proposed_emi(borrower: dict) -> float:
    loan_amount = float(borrower.get("requested_loan_inr") or 0.0)
    tenure = float(borrower.get("requested_tenure_months") or 0.0)
    return loan_amount / tenure if tenure > 0 else 0.0


class CashFlowAgent:
    """
    Weight: 35%
    Question: Can they repay? What is their verified income?
    Data used: transactions array (credits only)
    """

    def score(self, borrower: dict) -> dict:
        credits = _transactions(borrower, "credit")
        monthly_income = _monthly_sums(credits)
        monthly_values = list(monthly_income.values())

        avg_income = mean(monthly_values) if monthly_values else 0.0
        income_variance = (
            ((max(monthly_values) - min(monthly_values)) / avg_income) * 100.0
            if avg_income > 0 and monthly_values
            else 0.0
        )

        source_months: dict[str, set[str]] = defaultdict(set)
        for txn in credits:
            source = str(txn.get("description", "")).strip()
            if source:
                source_months[source].add(_month_key(txn))

        sources = {
            source for source, months in source_months.items() if len(months) >= 3
        }

        proposed_emi = _proposed_emi(borrower)
        dti = (proposed_emi / avg_income) if avg_income > 0 else 1.0

        coverage = (avg_income / proposed_emi) if proposed_emi > 0 else 0.0
        score = _clamp(coverage / 10.0)

        if income_variance > 30.0:
            score -= min(0.30, (income_variance - 30.0) / 100.0)

        if len(sources) >= 3:
            score += 0.05

        return {
            "agent": "cash_flow",
            "score": round(_clamp(score), 4),
            "avg_monthly_income_inr": round(avg_income, 2),
            "income_variance_pct": round(income_variance, 2),
            "distinct_sources": len(sources),
            "proposed_emi_inr": round(proposed_emi, 2),
            "initial_dti_pct": round(dti * 100.0, 2),
        }


class BureauAgent:
    """
    Weight: 15%
    Question: What does credit history say, and why?
    Data used: cibil_details
    """

    def score(self, borrower: dict) -> dict:
        details = borrower.get("cibil_details") or {}
        raw_score = details.get("score", borrower.get("cibil_score", 0))

        try:
            cibil_score = int(raw_score)
        except (TypeError, ValueError):
            cibil_score = 0

        score = cibil_score / 900.0

        delinquencies = details.get("delinquencies") or []
        if not isinstance(delinquencies, list):
            delinquencies = []

        most_recent: int | None = None
        delinquency_status: str | None = None

        for delinquency in delinquencies:
            if not isinstance(delinquency, dict):
                continue

            months_ago_raw = delinquency.get("months_ago")
            try:
                months_ago = int(months_ago_raw)
            except (TypeError, ValueError):
                months_ago = None

            status = str(delinquency.get("status", "")).lower() or None

            if months_ago is not None:
                most_recent = months_ago if most_recent is None else min(most_recent, months_ago)

            delinquency_status = status or delinquency_status

            if status == "resolved":
                if months_ago is not None and months_ago > 18:
                    score -= 0.02
                elif months_ago is not None and months_ago > 12:
                    score -= 0.05
            elif status == "open":
                score -= 0.25

        utilisation = float(details.get("credit_utilisation_pct") or 0.0)
        if utilisation > 80.0:
            score -= 0.25
        elif utilisation > 60.0:
            score -= 0.15

        if str(details.get("payment_consistency_last_12mo", "")).lower() == "clean":
            score += 0.05

        return {
            "agent": "bureau",
            "score": round(_clamp(score), 4),
            "cibil_score": cibil_score,
            "delinquency_count": len(delinquencies),
            "most_recent_delinquency_months_ago": most_recent,
            "delinquency_status": delinquency_status,
            "credit_utilisation_pct": round(utilisation, 2),
        }


class IncomeStabilityAgent:
    """
    Weight: 20%
    Question: Is the income real, consistent, and likely to continue?
    Data used: transactions array (credits)
    """

    def score(self, borrower: dict) -> dict:
        credits = _transactions(borrower, "credit")
        all_txns = _transactions(borrower)

        monthly_income = _monthly_sums(credits)
        months = sorted(monthly_income)
        monthly_values = [monthly_income[month] for month in months]

        total_credit = sum(_amount(txn) for txn in credits)
        recurring_credit = sum(
            _amount(txn)
            for txn in credits
            if str(txn.get("description", "")).startswith("Client_Retainer_")
        )
        consistency_pct = (recurring_credit / total_credit) * 100.0 if total_credit else 0.0

        if len(monthly_values) >= 6:
            first_avg = mean(monthly_values[:3])
            last_avg = mean(monthly_values[-3:])
            change_pct = ((last_avg - first_avg) / first_avg) * 100.0 if first_avg else 0.0
        else:
            change_pct = 0.0

        if change_pct > 5.0:
            income_trend = "growing"
        elif change_pct < -5.0:
            income_trend = "declining"
        else:
            income_trend = "stable"

        running_balance = 0.0
        stressed_days = 0
        for txn in sorted(all_txns, key=lambda item: str(item.get("date", ""))):
            if str(txn.get("type", "")).lower() == "credit":
                running_balance += _amount(txn)
            elif str(txn.get("type", "")).lower() == "debit":
                running_balance -= _amount(txn)

            if running_balance < 20_000.0:
                stressed_days += 1

        balance_stress_detected = stressed_days > 0

        consistency_score = consistency_pct / 100.0
        trend_score = {"growing": 1.0, "stable": 0.85, "declining": 0.55}[income_trend]
        balance_score = 0.65 if balance_stress_detected else 1.0

        score = (consistency_score * 0.45) + (trend_score * 0.35) + (balance_score * 0.20)

        return {
            "agent": "income_stability",
            "score": round(_clamp(score), 4),
            "source_consistency_pct": round(consistency_pct, 2),
            "income_trend": income_trend,
            "balance_stress_detected": balance_stress_detected,
        }


class ObligationAgent:
    """
    Weight: 30%
    Question: What are the actual obligations including undisclosed ones?
    Data used: transactions (debits) + declared_obligations + cibil_details
    """

    EMI_KEYWORDS = ("emi", "loan", "hdfc", "icici", "bajaj", "finance", "payment")

    def score(self, borrower: dict, cash_flow_result: dict) -> dict:
        debits = _transactions(borrower, "debit")
        declared = borrower.get("declared_obligations") or []
        proposed_emi = _proposed_emi(borrower)
        avg_income = float(cash_flow_result.get("avg_monthly_income_inr") or 0.0)

        recurring_obligations = self._detect_recurring_fixed_debits(debits)
        emi_like = [
            item
            for item in recurring_obligations
            if any(keyword in item["description"].lower() for keyword in self.EMI_KEYWORDS)
        ]

        declared_total = self._declared_monthly_total(declared)
        verified_total = sum(item["monthly_amount"] for item in recurring_obligations)
        undisclosed = len(emi_like) > len(declared) if isinstance(declared, list) else bool(emi_like)

        verified_dti = (
            ((verified_total + proposed_emi) / avg_income) * 100.0 if avg_income > 0 else 100.0
        )

        if verified_dti < 20.0:
            score = 0.95
        elif verified_dti < 35.0:
            score = 0.80
        elif verified_dti < 50.0:
            score = 0.60
        else:
            score = 0.30

        if undisclosed:
            score -= 0.15

        return {
            "agent": "obligation",
            "score": round(_clamp(score), 4),
            "detected_monthly_obligations_inr": round(verified_total, 2),
            "declared_monthly_obligations_inr": round(declared_total, 2),
            "undisclosed_obligations_detected": undisclosed,
            "verified_dti_pct": round(verified_dti, 2),
        }

    def _detect_recurring_fixed_debits(self, debits: list[dict]) -> list[dict[str, Any]]:
        by_description: dict[str, list[dict]] = defaultdict(list)
        for txn in debits:
            description = str(txn.get("description", "")).strip()
            if description:
                by_description[description].append(txn)

        recurring: list[dict[str, Any]] = []

        for description, txns in by_description.items():
            monthly = _monthly_sums(txns)
            months = sorted(monthly)
            if len(months) < 3:
                continue

            for idx in range(len(months) - 2):
                window = months[idx : idx + 3]
                values = [monthly[month] for month in window]
                avg_amount = mean(values)
                if avg_amount <= 0:
                    continue

                within_tolerance = all(
                    abs(amount - avg_amount) / avg_amount <= 0.10 for amount in values
                )
                consecutive = self._are_consecutive_months(window)

                if consecutive and within_tolerance:
                    recurring.append(
                        {
                            "description": description,
                            "monthly_amount": avg_amount,
                            "months_detected": len(months),
                        }
                    )
                    break

        return recurring

    @staticmethod
    def _are_consecutive_months(months: list[str]) -> bool:
        parsed = []
        for month in months:
            year, month_num = month.split("-")
            parsed.append((int(year), int(month_num)))

        for (year_a, month_a), (year_b, month_b) in zip(parsed, parsed[1:]):
            expected_year = year_a + (1 if month_a == 12 else 0)
            expected_month = 1 if month_a == 12 else month_a + 1
            if (year_b, month_b) != (expected_year, expected_month):
                return False

        return True

    @staticmethod
    def _declared_monthly_total(declared: Any) -> float:
        if not isinstance(declared, list):
            return 0.0

        total = 0.0
        for item in declared:
            if isinstance(item, dict):
                total += float(item.get("monthly_amount_inr") or item.get("amount") or 0.0)
            else:
                try:
                    total += float(item)
                except (TypeError, ValueError):
                    continue
        return total


def run_all_agents(borrower: dict, cash_flow_result: dict) -> list:
    """Instantiate and run all four agents, printing each result as it completes."""
    cash_flow_agent = CashFlowAgent()
    bureau_agent = BureauAgent()
    income_stability_agent = IncomeStabilityAgent()
    obligation_agent = ObligationAgent()

    results = []
    for result in (
        cash_flow_agent.score(borrower),
        bureau_agent.score(borrower),
        income_stability_agent.score(borrower),
        obligation_agent.score(borrower, cash_flow_result),
    ):
        print(f"{result['agent']}: score={result['score']:.4f}")
        results.append(result)

    return results
