"""
Annual Budget Builder & Stress Tester
Streamlit application: builds a driver-based annual budget live from
sidebar inputs, then stress tests every key assumption to surface which
inputs pose the greatest risk to the forecast.
"""

import copy
import json
from pathlib import Path

import pandas as pd
import plotly.graph_objects as go
from plotly.subplots import make_subplots
import streamlit as st

from budget_engine import (
    build_revenue_model,
    build_cost_model,
    build_pl,
    build_cash_flow,
    get_annual_summary,
)
from stress_tester import run_stress_test, get_fragility_score, SENSITIVITY_VARIABLES

# ---------------------------------------------------------------------------
# Page config
# ---------------------------------------------------------------------------
st.set_page_config(
    page_title="Budget Builder & Stress Tester",
    layout="wide",
    page_icon="📈",
)

SAMPLE_DATA_PATH = Path(__file__).parent / "sample_data" / "base_assumptions.json"

GREEN = "#1a9850"
RED = "#d73027"
AMBER = "#e67e22"
BLUE = "#1f4e79"
LIGHT_BLUE = "#2e75b6"


@st.cache_data
def load_sample_data():
    with open(SAMPLE_DATA_PATH, "r") as f:
        return json.load(f)


SAMPLE = load_sample_data()


def load_sample_into_state():
    """Callback for the 'Load Sample Company' button. Pushes the sample
    assumptions into every widget's session_state key so the sidebar
    resets to the base case on the next rerun.
    """
    rd = SAMPLE["revenue_drivers"]
    cd = SAMPLE["cost_drivers"]
    wc = SAMPLE["working_capital"]

    st.session_state.starting_customers = rd["starting_customers"]
    st.session_state.new_customers_per_month = rd["new_customers_per_month"]
    st.session_state.churn_rate_monthly = rd["churn_rate_monthly"] * 100
    st.session_state.avg_revenue_per_customer = rd["avg_revenue_per_customer"]
    st.session_state.price_increase_pct = rd["price_increase_pct"] * 100

    st.session_state.headcount = cd["headcount"]
    st.session_state.avg_salary = cd["avg_salary"]
    st.session_state.benefits_pct = cd["benefits_pct"] * 100
    st.session_state.cogs_pct_revenue = cd["cogs_pct_revenue"] * 100
    st.session_state.sm_pct_revenue = cd["sm_pct_revenue"] * 100
    st.session_state.rd_pct_revenue = cd["rd_pct_revenue"] * 100
    st.session_state.ga_pct_revenue = cd["ga_pct_revenue"] * 100
    st.session_state.rent_monthly = cd["rent_monthly"]
    st.session_state.other_opex_monthly = cd["other_opex_monthly"]

    st.session_state.days_receivable = wc["days_receivable"]
    st.session_state.days_payable = wc["days_payable"]
    st.session_state.capex_annual = wc["capex_annual"]


# ---------------------------------------------------------------------------
# Sidebar - driver inputs (all live, no submit button needed)
# ---------------------------------------------------------------------------
st.sidebar.title("Budget Drivers")
st.sidebar.button(
    "Load Sample Company",
    on_click=load_sample_into_state,
    use_container_width=True,
)
st.sidebar.divider()

def _init_default_state():
    """Seeds session_state with the sample values on first load only.
    Widgets below are created with `key=` alone (no `value=`) so that this
    initial seed and the Load Sample Company callback are the single
    source of truth for widget values - passing both `value` and `key`
    trips Streamlit's session-state widget policy warning.
    """
    rd = SAMPLE["revenue_drivers"]
    cd = SAMPLE["cost_drivers"]
    wc = SAMPLE["working_capital"]

    defaults = {
        "starting_customers": rd["starting_customers"],
        "new_customers_per_month": rd["new_customers_per_month"],
        "churn_rate_monthly": rd["churn_rate_monthly"] * 100,
        "avg_revenue_per_customer": rd["avg_revenue_per_customer"],
        "price_increase_pct": rd["price_increase_pct"] * 100,
        "headcount": cd["headcount"],
        "avg_salary": cd["avg_salary"],
        "benefits_pct": cd["benefits_pct"] * 100,
        "cogs_pct_revenue": cd["cogs_pct_revenue"] * 100,
        "sm_pct_revenue": cd["sm_pct_revenue"] * 100,
        "rd_pct_revenue": cd["rd_pct_revenue"] * 100,
        "ga_pct_revenue": cd["ga_pct_revenue"] * 100,
        "rent_monthly": cd["rent_monthly"],
        "other_opex_monthly": cd["other_opex_monthly"],
        "days_receivable": wc["days_receivable"],
        "days_payable": wc["days_payable"],
        "capex_annual": wc["capex_annual"],
    }
    for key, value in defaults.items():
        st.session_state.setdefault(key, value)


_init_default_state()

with st.sidebar.expander("Revenue Drivers", expanded=True):
    st.number_input("Starting Customers", min_value=0, step=10, key="starting_customers")
    st.number_input(
        "New Customers per Month", min_value=0, step=1, key="new_customers_per_month"
    )
    st.slider(
        "Monthly Churn Rate %",
        min_value=0.0,
        max_value=10.0,
        step=0.1,
        key="churn_rate_monthly",
    )
    st.number_input(
        "Avg Revenue per Customer $", min_value=0, step=50, key="avg_revenue_per_customer"
    )
    st.slider(
        "Annual Price Increase %",
        min_value=0.0,
        max_value=10.0,
        step=0.5,
        key="price_increase_pct",
    )

with st.sidebar.expander("Cost Drivers", expanded=True):
    st.number_input("Headcount", min_value=0, step=1, key="headcount")
    st.number_input("Avg Salary $", min_value=0, step=1000, key="avg_salary")
    st.slider(
        "Benefits % of Salary", min_value=0.0, max_value=40.0, step=1.0, key="benefits_pct"
    )
    st.slider(
        "COGS % of Revenue", min_value=0.0, max_value=60.0, step=1.0, key="cogs_pct_revenue"
    )
    st.slider(
        "S&M % of Revenue", min_value=0.0, max_value=30.0, step=1.0, key="sm_pct_revenue"
    )
    st.slider(
        "R&D % of Revenue", min_value=0.0, max_value=30.0, step=1.0, key="rd_pct_revenue"
    )
    st.slider(
        "G&A % of Revenue", min_value=0.0, max_value=20.0, step=1.0, key="ga_pct_revenue"
    )
    st.number_input("Monthly Rent $", min_value=0, step=500, key="rent_monthly")
    st.number_input(
        "Other Monthly OpEx $", min_value=0, step=500, key="other_opex_monthly"
    )

with st.sidebar.expander("Working Capital", expanded=True):
    st.number_input("Days Receivable", min_value=0, step=5, key="days_receivable")
    st.number_input("Days Payable", min_value=0, step=5, key="days_payable")
    st.number_input("Annual CapEx $", min_value=0, step=5000, key="capex_annual")


def build_assumptions_from_state():
    """Reads the current sidebar widget state and assembles it into the
    nested assumptions dict the budget engine expects. Percent sliders are
    stored in session_state as whole numbers (e.g. 2.0) and converted back
    to decimals here.
    """
    return {
        "company_name": SAMPLE.get("company_name", "Your Company"),
        "fiscal_year": SAMPLE.get("fiscal_year", 2025),
        "revenue_drivers": {
            "starting_customers": st.session_state.starting_customers,
            "new_customers_per_month": st.session_state.new_customers_per_month,
            "churn_rate_monthly": st.session_state.churn_rate_monthly / 100,
            "avg_revenue_per_customer": st.session_state.avg_revenue_per_customer,
            "price_increase_pct": st.session_state.price_increase_pct / 100,
        },
        "cost_drivers": {
            "headcount": st.session_state.headcount,
            "avg_salary": st.session_state.avg_salary,
            "benefits_pct": st.session_state.benefits_pct / 100,
            "cogs_pct_revenue": st.session_state.cogs_pct_revenue / 100,
            "sm_pct_revenue": st.session_state.sm_pct_revenue / 100,
            "rd_pct_revenue": st.session_state.rd_pct_revenue / 100,
            "ga_pct_revenue": st.session_state.ga_pct_revenue / 100,
            "rent_monthly": st.session_state.rent_monthly,
            "other_opex_monthly": st.session_state.other_opex_monthly,
        },
        "working_capital": {
            "days_receivable": st.session_state.days_receivable,
            "days_payable": st.session_state.days_payable,
            "capex_annual": st.session_state.capex_annual,
        },
    }


@st.cache_data(show_spinner=False)
def run_engine(assumptions_dict):
    """Runs the full budget engine end to end. Cached on the assumptions
    dict so the model only recomputes when a driver actually changes.
    """
    revenue_df = build_revenue_model(assumptions_dict["revenue_drivers"])
    cost_df = build_cost_model(assumptions_dict["cost_drivers"], revenue_df)
    pl_df = build_pl(revenue_df, cost_df)
    cash_df = build_cash_flow(pl_df, assumptions_dict["working_capital"])
    summary = get_annual_summary(pl_df, cash_df)
    return revenue_df, cost_df, pl_df, cash_df, summary


def run_scenario_summary(assumptions_dict):
    revenue_df = build_revenue_model(assumptions_dict["revenue_drivers"])
    cost_df = build_cost_model(assumptions_dict["cost_drivers"], revenue_df)
    pl_df = build_pl(revenue_df, cost_df)
    cash_df = build_cash_flow(pl_df, assumptions_dict["working_capital"])
    return get_annual_summary(pl_df, cash_df)


assumptions = build_assumptions_from_state()
revenue_df, cost_df, pl_df, cash_df, summary = run_engine(assumptions)

# ---------------------------------------------------------------------------
# Section 1: Header
# ---------------------------------------------------------------------------
st.title("Annual Budget Builder & Stress Tester")
st.markdown(
    "Build a bottom-up budget from operational drivers, then automatically "
    "stress test every assumption to identify forecast risk before you "
    "present to leadership"
)
st.divider()

# ---------------------------------------------------------------------------
# Section 3: Annual Summary KPIs
# ---------------------------------------------------------------------------
st.subheader("Annual Summary")
kpi1, kpi2, kpi3, kpi4 = st.columns(4)
kpi1.metric("Total Annual Revenue", f"${summary['total_revenue']:,.0f}")
kpi2.metric(
    "Annual EBITDA",
    f"${summary['total_ebitda']:,.0f}",
    delta=f"{summary['ebitda_margin'] * 100:.1f}% margin",
)
kpi3.metric("Ending Cash Balance", f"${summary['ending_cash']:,.0f}")
kpi4.metric("Total People Cost", f"${summary['total_headcount_cost']:,.0f}")
st.divider()

# ---------------------------------------------------------------------------
# Section 4: Monthly P&L Table
# ---------------------------------------------------------------------------
st.subheader("Monthly P&L")

MONEY_ROWS = [
    "Revenue",
    "COGS",
    "Gross_Profit",
    "SalesMarketing",
    "RD",
    "GA",
    "Rent",
    "Other_OpEx",
    "People_Cost",
    "Total_OpEx",
    "EBITDA",
]
PCT_ROWS = ["Gross_Margin_Pct", "EBITDA_Margin_Pct"]

pl_transposed = pl_df.set_index("Month").T
pl_transposed.columns = [f"Month {m}" for m in pl_transposed.columns]

ebitda_is_positive = pl_transposed.loc["EBITDA"] >= 0


def format_row(row):
    if row.name in PCT_ROWS:
        return [f"{v * 100:.1f}%" for v in row]
    return [f"${v:,.0f}" for v in row]


def highlight_ebitda_row(row):
    if row.name == "EBITDA":
        return [
            f"background-color: {GREEN if positive else RED}; color: white"
            for positive in ebitda_is_positive
        ]
    return [""] * len(row)


pl_formatted = pl_transposed.apply(format_row, axis=1, result_type="expand")
pl_formatted.columns = pl_transposed.columns
pl_styled = pl_formatted.style.apply(highlight_ebitda_row, axis=1)
st.dataframe(pl_styled, use_container_width=True)

st.download_button(
    "Download Monthly P&L (CSV)",
    data=pl_df.to_csv(index=False).encode("utf-8"),
    file_name="monthly_pl.csv",
    mime="text/csv",
    key="download_pl_section4",
)
st.divider()

# ---------------------------------------------------------------------------
# Section 5: Charts
# ---------------------------------------------------------------------------
st.subheader("Charts")

row1_col1, row1_col2 = st.columns(2)
row2_col1, row2_col2 = st.columns(2)

with row1_col1:
    fig_revenue = make_subplots(specs=[[{"secondary_y": True}]])
    fig_revenue.add_trace(
        go.Bar(x=pl_df["Month"], y=pl_df["Revenue"], name="Revenue", marker_color=BLUE),
        secondary_y=False,
    )
    fig_revenue.add_trace(
        go.Scatter(
            x=revenue_df["Month"],
            y=revenue_df["Customers"],
            name="Customers",
            mode="lines+markers",
            line=dict(color=AMBER),
        ),
        secondary_y=True,
    )
    fig_revenue.update_layout(
        title="Monthly Revenue & Customer Count",
        legend=dict(orientation="h", y=-0.2),
        margin=dict(t=50),
    )
    fig_revenue.update_yaxes(title_text="Revenue ($)", secondary_y=False)
    fig_revenue.update_yaxes(title_text="Customers", secondary_y=True)
    st.plotly_chart(fig_revenue, use_container_width=True)

with row1_col2:
    ebitda_colors = [GREEN if v >= 0 else RED for v in pl_df["EBITDA"]]
    fig_ebitda = go.Figure(
        go.Bar(x=pl_df["Month"], y=pl_df["EBITDA"], marker_color=ebitda_colors, name="EBITDA")
    )
    fig_ebitda.update_layout(
        title="Monthly EBITDA", xaxis_title="Month", yaxis_title="EBITDA ($)", margin=dict(t=50)
    )
    st.plotly_chart(fig_ebitda, use_container_width=True)

with row2_col1:
    cost_breakdown = pd.DataFrame(
        {
            "Month": pl_df["Month"],
            "People": pl_df["People_Cost"],
            "COGS": pl_df["COGS"],
            "S&M": pl_df["SalesMarketing"],
            "R&D": pl_df["RD"],
            "G&A": pl_df["GA"],
            "Other": pl_df["Rent"] + pl_df["Other_OpEx"],
        }
    )
    cost_colors = {
        "People": BLUE,
        "COGS": LIGHT_BLUE,
        "S&M": "#9dc3e6",
        "R&D": "#bdd7ee",
        "G&A": "#deebf7",
        "Other": "#7f7f7f",
    }
    fig_costs = go.Figure()
    for label, color in cost_colors.items():
        fig_costs.add_trace(
            go.Bar(x=cost_breakdown["Month"], y=cost_breakdown[label], name=label, marker_color=color)
        )
    fig_costs.update_layout(
        title="Cost Breakdown by Month",
        barmode="stack",
        xaxis_title="Month",
        yaxis_title="Cost ($)",
        margin=dict(t=50),
    )
    st.plotly_chart(fig_costs, use_container_width=True)

with row2_col2:
    fig_cash = go.Figure(
        go.Scatter(
            x=cash_df["Month"],
            y=cash_df["Ending_Cash_Balance"],
            mode="lines+markers",
            line=dict(color=BLUE),
            fill="tozeroy",
        )
    )
    fig_cash.update_layout(
        title="Cumulative Cash Balance",
        xaxis_title="Month",
        yaxis_title="Cash Balance ($)",
        margin=dict(t=50),
    )
    st.plotly_chart(fig_cash, use_container_width=True)

st.divider()

# ---------------------------------------------------------------------------
# Section 6: Stress Testing
# ---------------------------------------------------------------------------
st.header("Stress Test & Sensitivity Analysis")
st.markdown(
    "Each assumption is varied from -30% to +30% to show its impact on annual EBITDA"
)

run_stress_clicked = st.button("Run Full Stress Test", type="primary", key="run_stress_test")

if run_stress_clicked:
    progress = st.progress(0, text="Running stress tests...")
    results = {}
    variable_items = list(SENSITIVITY_VARIABLES.items())
    for i, (name, path) in enumerate(variable_items):
        results[name] = run_stress_test(assumptions, name, path)
        progress.progress((i + 1) / len(variable_items), text=f"Stress testing {name}...")
    progress.empty()
    st.session_state["stress_results"] = results

if st.session_state.get("stress_results"):
    stress_results = st.session_state["stress_results"]

    st.subheader("Fragility Scorecard")
    st.markdown(
        "Ranked by the EBITDA impact of a 10% adverse move in each assumption — "
        "the key signal for which inputs threaten this forecast most."
    )

    fragility_df = get_fragility_score(stress_results)
    fragility_display = pd.DataFrame(
        {
            "Variable": fragility_df["Variable"].str.replace("_", " ").str.title(),
            "Base EBITDA": fragility_df["Base_EBITDA"].apply(lambda v: f"${v:,.0f}"),
            "Adverse Move": fragility_df["Adverse_Scenario"],
            "EBITDA Impact": fragility_df["EBITDA_Impact"].apply(lambda v: f"${v:,.0f}"),
            "Risk Level": fragility_df["Risk_Level"],
        }
    )

    def color_risk_level(val):
        color_map = {"High": RED, "Medium": AMBER, "Low": GREEN}
        return f"background-color: {color_map.get(val, '')}; color: white"

    st.dataframe(
        fragility_display.style.map(color_risk_level, subset=["Risk Level"]),
        use_container_width=True,
    )

    st.subheader("Individual Sensitivity Charts")
    variable_names = list(stress_results.keys())
    for i in range(0, len(variable_names), 2):
        chart_cols = st.columns(2)
        for offset, chart_col in enumerate(chart_cols):
            idx = i + offset
            if idx >= len(variable_names):
                continue
            variable_name = variable_names[idx]
            variable_df = stress_results[variable_name]
            base_value = variable_df.loc[
                variable_df["Scenario"] == "+0%", "Variable_Value"
            ].values[0]

            fig_sensitivity = go.Figure(
                go.Scatter(
                    x=variable_df["Variable_Value"],
                    y=variable_df["Annual_EBITDA"],
                    mode="lines+markers",
                    line=dict(color=BLUE),
                    marker=dict(size=8),
                )
            )
            fig_sensitivity.add_vline(
                x=base_value, line_dash="dash", line_color="gray", annotation_text="Base Case"
            )
            fig_sensitivity.update_layout(
                title=f"EBITDA Sensitivity: {variable_name.replace('_', ' ').title()}",
                xaxis_title=variable_name.replace("_", " ").title(),
                yaxis_title="Annual EBITDA ($)",
                height=350,
                margin=dict(t=50),
            )
            chart_col.plotly_chart(fig_sensitivity, use_container_width=True)

st.divider()

# ---------------------------------------------------------------------------
# Section 7: Scenario Comparison
# ---------------------------------------------------------------------------
st.header("Scenario Comparison")

bull_assumptions = copy.deepcopy(assumptions)
bull_assumptions["revenue_drivers"]["churn_rate_monthly"] *= 0.75
bull_assumptions["revenue_drivers"]["new_customers_per_month"] *= 1.20
bull_assumptions["revenue_drivers"]["price_increase_pct"] += 0.02

bear_assumptions = copy.deepcopy(assumptions)
bear_assumptions["revenue_drivers"]["churn_rate_monthly"] *= 1.25
bear_assumptions["revenue_drivers"]["new_customers_per_month"] *= 0.80
bear_assumptions["revenue_drivers"]["price_increase_pct"] = max(
    bear_assumptions["revenue_drivers"]["price_increase_pct"] - 0.02, 0.0
)

base_summary = summary
bull_summary = run_scenario_summary(bull_assumptions)
bear_summary = run_scenario_summary(bear_assumptions)

scenario_comparison_df = pd.DataFrame(
    {
        "Metric": ["Revenue", "EBITDA", "EBITDA Margin"],
        "Base Case": [
            base_summary["total_revenue"],
            base_summary["total_ebitda"],
            base_summary["ebitda_margin"],
        ],
        "Bull Case": [
            bull_summary["total_revenue"],
            bull_summary["total_ebitda"],
            bull_summary["ebitda_margin"],
        ],
        "Bear Case": [
            bear_summary["total_revenue"],
            bear_summary["total_ebitda"],
            bear_summary["ebitda_margin"],
        ],
    }
)

base_col, bull_col, bear_col = st.columns(3)

with base_col:
    st.markdown("### Base Case")
    st.metric("Revenue", f"${base_summary['total_revenue']:,.0f}")
    st.metric("EBITDA", f"${base_summary['total_ebitda']:,.0f}")
    st.metric("EBITDA Margin", f"{base_summary['ebitda_margin'] * 100:.1f}%")

with bull_col:
    st.markdown("### Bull Case")
    st.caption("Churn -25% · New Customers +20% · Price Increase +2pp")
    st.metric(
        "Revenue",
        f"${bull_summary['total_revenue']:,.0f}",
        delta=f"${bull_summary['total_revenue'] - base_summary['total_revenue']:,.0f}",
    )
    st.metric(
        "EBITDA",
        f"${bull_summary['total_ebitda']:,.0f}",
        delta=f"${bull_summary['total_ebitda'] - base_summary['total_ebitda']:,.0f}",
    )
    st.metric(
        "EBITDA Margin",
        f"{bull_summary['ebitda_margin'] * 100:.1f}%",
        delta=f"{(bull_summary['ebitda_margin'] - base_summary['ebitda_margin']) * 100:.1f}pp",
    )

with bear_col:
    st.markdown("### Bear Case")
    st.caption("Churn +25% · New Customers -20% · Price Increase -2pp")
    st.metric(
        "Revenue",
        f"${bear_summary['total_revenue']:,.0f}",
        delta=f"${bear_summary['total_revenue'] - base_summary['total_revenue']:,.0f}",
    )
    st.metric(
        "EBITDA",
        f"${bear_summary['total_ebitda']:,.0f}",
        delta=f"${bear_summary['total_ebitda'] - base_summary['total_ebitda']:,.0f}",
    )
    st.metric(
        "EBITDA Margin",
        f"{bear_summary['ebitda_margin'] * 100:.1f}%",
        delta=f"{(bear_summary['ebitda_margin'] - base_summary['ebitda_margin']) * 100:.1f}pp",
    )

st.divider()

# ---------------------------------------------------------------------------
# Section 8: Export
# ---------------------------------------------------------------------------
st.header("Export")
exp_col1, exp_col2, exp_col3 = st.columns(3)

with exp_col1:
    st.download_button(
        "Download Monthly P&L (CSV)",
        data=pl_df.to_csv(index=False).encode("utf-8"),
        file_name="monthly_pl.csv",
        mime="text/csv",
        use_container_width=True,
        key="download_pl_section8",
    )

with exp_col2:
    if st.session_state.get("stress_results"):
        combined_stress = pd.concat(
            list(st.session_state["stress_results"].values()), ignore_index=True
        )
        st.download_button(
            "Download Stress Test Results (CSV)",
            data=combined_stress.to_csv(index=False).encode("utf-8"),
            file_name="stress_test_results.csv",
            mime="text/csv",
            use_container_width=True,
            key="download_stress_section8",
        )
    else:
        st.button(
            "Download Stress Test Results (CSV)",
            disabled=True,
            help="Run the stress test first",
            use_container_width=True,
            key="download_stress_disabled",
        )

with exp_col3:
    st.download_button(
        "Download Scenario Comparison (CSV)",
        data=scenario_comparison_df.to_csv(index=False).encode("utf-8"),
        file_name="scenario_comparison.csv",
        mime="text/csv",
        use_container_width=True,
        key="download_scenario_section8",
    )
