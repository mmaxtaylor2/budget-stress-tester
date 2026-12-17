# Annual Budget Builder & Stress Tester

Builds a full annual budget from operational drivers and automatically stress tests every key assumption to identify which inputs pose the greatest risk to the forecast — giving FP&A teams the ability to pressure test a budget before presenting to leadership.

## What It Does
- Builds a complete bottom-up P&L from operational drivers: customer count, churn, pricing, headcount, and cost ratios
- Models 12 months of revenue, costs, gross profit, EBITDA, and cash flow dynamically
- Automatically stress tests 8 key assumptions from -30% to +30% in a single click
- Ranks every assumption by its EBITDA impact to surface the most fragile forecast inputs
- Generates Base, Bull, and Bear case scenarios side by side for leadership presentations
- Exports full P&L, stress test results, and scenario comparison as CSV

## Results at a Glance

![Driver sensitivity tornado](assets/sensitivity_tornado.svg)

- Using the sample Acme Corp budget, **headcount and average salary** are the biggest EBITDA levers: a 20% move swings annual EBITDA by about **$1.07M**
- COGS % and revenue per customer come next; churn and price increases barely move the result at ±20%

## Why It Matters
Most budget models just track numbers. This tool builds the budget from operational drivers and then automatically pressure tests every assumption — so before you walk into a board meeting you already know which inputs could blow up the forecast and by how much. That is the difference between a budget and a decision-ready financial plan.

## Tech Stack
Python • Streamlit • Pandas • NumPy • Plotly

## How to Run
git clone https://github.com/mmaxtaylor2/budget-stress-tester
cd budget-stress-tester
pip install -r requirements.txt
streamlit run app.py

## Key Features
- Live updating model — every input change instantly recalculates the full P&L
- Fragility Scorecard — ranks assumptions by downside EBITDA risk
- 8 individual sensitivity charts showing EBITDA response curves
- Three-scenario comparison (Base/Bull/Bear) built automatically

## Skills
FP&A • Driver-Based Budgeting • Scenario Analysis • Stress Testing • Sensitivity Analysis • Python • Streamlit • Pandas • NumPy • Plotly • Workflow Automation
