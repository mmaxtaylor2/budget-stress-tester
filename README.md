# Budget Builder & Stress Tester

**Skills:** Python (pandas, NumPy, Plotly) · Streamlit · driver-based budgeting · sensitivity analysis

**Keywords:** Annual budgeting · Driver-based planning · Sensitivity analysis · Scenario analysis · Financial planning

I wanted to know which budget assumption matters most before anyone presents the budget. The app builds a 12-month P&L from operating drivers (customers, churn, pricing, headcount, cost ratios), then moves each of 8 assumptions from −30% to +30% and ranks them by how much they move EBITDA.

![Driver sensitivity tornado](assets/sensitivity_tornado.svg)

**What I found** (sample company)
- **Headcount and average salary are the biggest levers.** A 20% change in either one moves annual EBITDA by about $1.07M
- **Cost of goods sold % ($0.60M) and revenue per customer ($0.47M)** come next
- **Churn and price increases barely matter at ±20%** (about $0.05M and $0.01M), because changes there take months to build up in a 12-month budget

**What it does:** a full monthly P&L and cash flow, the 8-driver stress test, a fragility ranking, base/bull/bear scenarios side by side, and CSV export.

**Run it:**
```bash
pip install -r requirements.txt
streamlit run app.py
```

## Pipeline

```mermaid
flowchart LR
    S0["Driver assumptions<br/>JSON"]
    S1["Monthly P&L<br/>and cash flow"]
    S2["Stress test<br/>8 drivers, ±30%"]
    S3["Fragility ranking"]
    S4["Base / bull / bear"]
    S0 --> S1 --> S2 --> S3 --> S4
```
