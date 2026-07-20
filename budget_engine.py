"""
Budget Engine
Builds a monthly, driver-based revenue model, cost model, P&L, and cash
flow statement, then rolls them up into an annual summary.
"""

import pandas as pd

STARTING_CASH = 500_000


def build_revenue_model(drivers, months=12):
    """Builds a monthly revenue model from operational drivers.

    Customers roll forward month over month: new customers are added and
    churn is applied to the prior month's ending customer count. The annual
    price increase is smoothed into an equivalent monthly growth rate so a
    single 12-month run still reflects it.
    """
    starting_customers = drivers["starting_customers"]
    new_customers_per_month = drivers["new_customers_per_month"]
    churn_rate_monthly = drivers["churn_rate_monthly"]
    avg_revenue_per_customer = drivers["avg_revenue_per_customer"]
    price_increase_pct = drivers.get("price_increase_pct", 0.0)

    monthly_price_growth = (1 + price_increase_pct) ** (1 / 12) - 1

    rows = []
    customers = starting_customers
    cumulative_revenue = 0.0

    for month in range(1, months + 1):
        churned_customers = customers * churn_rate_monthly
        new_customers = new_customers_per_month
        customers = customers - churned_customers + new_customers

        price = avg_revenue_per_customer * (1 + monthly_price_growth) ** (month - 1)
        net_revenue = customers * price
        cumulative_revenue += net_revenue

        rows.append(
            {
                "Month": month,
                "Customers": customers,
                "New_Customers": new_customers,
                "Churned_Customers": churned_customers,
                "Net_Revenue": net_revenue,
                "Cumulative_Revenue": cumulative_revenue,
            }
        )

    return pd.DataFrame(rows)


def build_cost_model(drivers, revenue_df, months=12):
    """Builds a monthly cost model. Revenue-linked costs scale with the
    monthly revenue produced by build_revenue_model; people and fixed
    costs are flat month to month.
    """
    headcount = drivers["headcount"]
    avg_salary = drivers["avg_salary"]
    benefits_pct = drivers["benefits_pct"]
    cogs_pct_revenue = drivers["cogs_pct_revenue"]
    sm_pct_revenue = drivers["sm_pct_revenue"]
    rd_pct_revenue = drivers["rd_pct_revenue"]
    ga_pct_revenue = drivers["ga_pct_revenue"]
    rent_monthly = drivers["rent_monthly"]
    other_opex_monthly = drivers["other_opex_monthly"]

    people_cost_monthly = (headcount * avg_salary * (1 + benefits_pct)) / 12

    rows = []
    for month in range(1, months + 1):
        revenue = revenue_df.loc[revenue_df["Month"] == month, "Net_Revenue"].values[0]
        rows.append(
            {
                "Month": month,
                "People_Cost": people_cost_monthly,
                "COGS": cogs_pct_revenue * revenue,
                "SalesMarketing": sm_pct_revenue * revenue,
                "RD": rd_pct_revenue * revenue,
                "GA": ga_pct_revenue * revenue,
                "Rent": rent_monthly,
                "Other_OpEx": other_opex_monthly,
            }
        )

    return pd.DataFrame(rows)


def build_pl(revenue_df, cost_df):
    """Combines the revenue and cost models into a full monthly P&L."""
    pl_df = pd.merge(
        revenue_df[["Month", "Net_Revenue"]].rename(columns={"Net_Revenue": "Revenue"}),
        cost_df,
        on="Month",
    )

    pl_df["Gross_Profit"] = pl_df["Revenue"] - pl_df["COGS"]
    pl_df["Gross_Margin_Pct"] = pl_df["Gross_Profit"] / pl_df["Revenue"]

    pl_df["Total_OpEx"] = (
        pl_df["SalesMarketing"]
        + pl_df["RD"]
        + pl_df["GA"]
        + pl_df["Rent"]
        + pl_df["Other_OpEx"]
        + pl_df["People_Cost"]
    )

    pl_df["EBITDA"] = pl_df["Gross_Profit"] - pl_df["Total_OpEx"]
    pl_df["EBITDA_Margin_Pct"] = pl_df["EBITDA"] / pl_df["Revenue"]

    return pl_df[
        [
            "Month",
            "Revenue",
            "COGS",
            "Gross_Profit",
            "Gross_Margin_Pct",
            "SalesMarketing",
            "RD",
            "GA",
            "Rent",
            "Other_OpEx",
            "People_Cost",
            "Total_OpEx",
            "EBITDA",
            "EBITDA_Margin_Pct",
        ]
    ]


def build_cash_flow(pl_df, working_capital):
    """Builds a simplified monthly cash flow statement. Receivables and
    payables are approximated from DSO/DPO applied to monthly revenue and
    COGS on a 365-day annual basis.
    """
    days_receivable = working_capital["days_receivable"]
    days_payable = working_capital["days_payable"]
    capex_annual = working_capital["capex_annual"]
    capex_monthly = capex_annual / 12

    df = pl_df[["Month", "Revenue", "COGS", "EBITDA"]].copy()
    df["AR_Balance"] = (df["Revenue"] * 12 / 365) * days_receivable
    df["AP_Balance"] = (df["COGS"] * 12 / 365) * days_payable
    df["Change_AR"] = df["AR_Balance"].diff().fillna(df["AR_Balance"])
    df["Change_AP"] = df["AP_Balance"].diff().fillna(df["AP_Balance"])
    df["CapEx"] = capex_monthly

    df["Operating_Cash_Flow"] = (
        df["EBITDA"] - df["Change_AR"] + df["Change_AP"] - df["CapEx"]
    )
    df["Ending_Cash_Balance"] = STARTING_CASH + df["Operating_Cash_Flow"].cumsum()

    return df[
        [
            "Month",
            "Operating_Cash_Flow",
            "Change_AR",
            "Change_AP",
            "CapEx",
            "Ending_Cash_Balance",
        ]
    ]


def get_annual_summary(pl_df, cash_df):
    """Rolls the monthly P&L and cash flow up into annual totals."""
    total_revenue = pl_df["Revenue"].sum()
    total_ebitda = pl_df["EBITDA"].sum()
    total_gross_profit = pl_df["Gross_Profit"].sum()

    return {
        "total_revenue": total_revenue,
        "total_ebitda": total_ebitda,
        "ebitda_margin": total_ebitda / total_revenue if total_revenue else 0.0,
        "ending_cash": cash_df["Ending_Cash_Balance"].iloc[-1],
        "total_headcount_cost": pl_df["People_Cost"].sum(),
        "gross_margin": total_gross_profit / total_revenue if total_revenue else 0.0,
    }
