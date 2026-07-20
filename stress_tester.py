"""
Stress Tester
Varies individual budget assumptions across a range and re-runs the full
budget engine for each step, so the impact of any single driver on annual
EBITDA can be isolated and ranked.
"""

import copy

import numpy as np
import pandas as pd

from budget_engine import build_revenue_model, build_cost_model, build_pl, build_cash_flow, get_annual_summary

# Variables included in the full sensitivity sweep, mapped to their
# dot-notation path inside the assumptions dict.
SENSITIVITY_VARIABLES = {
    "churn_rate_monthly": "revenue_drivers.churn_rate_monthly",
    "new_customers_per_month": "revenue_drivers.new_customers_per_month",
    "avg_revenue_per_customer": "revenue_drivers.avg_revenue_per_customer",
    "cogs_pct_revenue": "cost_drivers.cogs_pct_revenue",
    "headcount": "cost_drivers.headcount",
    "avg_salary": "cost_drivers.avg_salary",
    "sm_pct_revenue": "cost_drivers.sm_pct_revenue",
    "price_increase_pct": "revenue_drivers.price_increase_pct",
}

# Direction of change that hurts EBITDA for each variable. Used to pick
# which side of the sensitivity sweep represents the "adverse" 10% move.
ADVERSE_DIRECTION = {
    "churn_rate_monthly": "up",
    "new_customers_per_month": "down",
    "avg_revenue_per_customer": "down",
    "cogs_pct_revenue": "up",
    "headcount": "up",
    "avg_salary": "up",
    "sm_pct_revenue": "up",
    "price_increase_pct": "down",
}


def _get_nested(d, path):
    value = d
    for key in path.split("."):
        value = value[key]
    return value


def _set_nested(d, path, value):
    keys = path.split(".")
    obj = d
    for key in keys[:-1]:
        obj = obj[key]
    obj[keys[-1]] = value


def _run_engine(assumptions):
    revenue_df = build_revenue_model(assumptions["revenue_drivers"])
    cost_df = build_cost_model(assumptions["cost_drivers"], revenue_df)
    pl_df = build_pl(revenue_df, cost_df)
    cash_df = build_cash_flow(pl_df, assumptions["working_capital"])
    return get_annual_summary(pl_df, cash_df)


def run_stress_test(base_assumptions, variable_name, variable_path, range_pct=0.30, steps=7):
    """Varies a single input from -range_pct to +range_pct in `steps` even
    increments, re-running the full budget engine at each step.
    """
    base_value = _get_nested(base_assumptions, variable_path)
    pct_changes = np.linspace(-range_pct, range_pct, steps)

    rows = []
    for pct in pct_changes:
        scenario_assumptions = copy.deepcopy(base_assumptions)
        new_value = base_value * (1 + pct)
        _set_nested(scenario_assumptions, variable_path, new_value)

        summary = _run_engine(scenario_assumptions)

        rows.append(
            {
                "Scenario": f"{pct * 100:+.0f}%",
                "Variable_Value": new_value,
                "Annual_Revenue": summary["total_revenue"],
                "Annual_EBITDA": summary["total_ebitda"],
                "EBITDA_Margin": summary["ebitda_margin"],
                "Ending_Cash": summary["ending_cash"],
            }
        )

    return pd.DataFrame(rows).assign(Variable=variable_name)


def run_full_sensitivity(base_assumptions):
    """Runs run_stress_test for all 8 key variables and returns a dict of
    results keyed by variable name.
    """
    return {
        name: run_stress_test(base_assumptions, name, path)
        for name, path in SENSITIVITY_VARIABLES.items()
    }


def get_fragility_score(sensitivity_results):
    """Scores each variable by the EBITDA impact of a 10% adverse move,
    ranked from most to least fragile. This is the key risk output of the
    stress tester.
    """
    rows = []
    for variable_name, df in sensitivity_results.items():
        base_row = df.loc[df["Scenario"] == "+0%"]
        base_ebitda = base_row["Annual_EBITDA"].values[0]

        direction = ADVERSE_DIRECTION.get(variable_name, "up")
        adverse_scenario = "+10%" if direction == "up" else "-10%"
        adverse_row = df.loc[df["Scenario"] == adverse_scenario]
        adverse_ebitda = adverse_row["Annual_EBITDA"].values[0]

        ebitda_impact = adverse_ebitda - base_ebitda
        abs_impact = abs(ebitda_impact)

        if abs_impact > 50_000:
            risk_level = "High"
        elif abs_impact > 20_000:
            risk_level = "Medium"
        else:
            risk_level = "Low"

        rows.append(
            {
                "Variable": variable_name,
                "Base_EBITDA": base_ebitda,
                "Adverse_Scenario": adverse_scenario,
                "Adverse_EBITDA": adverse_ebitda,
                "EBITDA_Impact": ebitda_impact,
                "Abs_Impact": abs_impact,
                "Risk_Level": risk_level,
            }
        )

    return (
        pd.DataFrame(rows)
        .sort_values("Abs_Impact", ascending=False)
        .reset_index(drop=True)
    )
