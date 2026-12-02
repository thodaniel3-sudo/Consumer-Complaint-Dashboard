# Consumer Complaint Monitoring and Response Dashboard
**AnalystLab Africa — Week 4 Data Analytics Track**

## Overview
This project is an interactive Power BI dashboard analyzing 62,516 CFPB consumer-complaint records against Bank of America (1 May 2017 – 28 Aug 2023). It monitors volume trends, product/issue concentration, recorded company responses, and CFPB complaint-forwarding intervals.

## Business Problem
Stakeholders lack a consolidated view of complaint activity and frequently confuse forwarding interval with resolution time. This project delivers a trustworthy monitoring tool with explicit KPI definitions.

## Data Preparation
- Original dataset preserved in `data/original/`.
- Cleaned dataset generated via Python (`scripts/01_clean.py`) and saved to `data/processed/`.
- Blanks in `sub_issue`, `company_public_response`, and `timely_response` were preserved as informative labels, not imputed.
- Forwarding interval = `Date received` − `Date submitted` (CFPB referral time).

## KPI Definitions & Validation
- Validated all KPIs using Python (`scripts/02_validate_kpis.py`) before building Power BI measures.
- **Timely Response %** = Yes / (Yes + No). Blank ("In progress") records excluded from the denominator and reported separately.
- Cross-referenced Power BI DAX measures against `documentation/kpi_validation_results.json`.

## Dashboard Pages
1. **Executive Overview:** KPIs, monthly trend, product distribution.
2. **Product & Issue Analysis:** Product, sub-product, top issues, and a product-by-issue heatmap.
3. **Company Response Analysis:** Response categories, timely vs. untimely, in-progress.
4. **Timeline Analysis:** Monthly trends, forwarding interval distribution, forwarding days by product.

## Key Findings
- Complaint volume grew from 5,394 in 2017 to a peak of 12,953 in 2022.
- Checking/savings accounts and credit cards account for 65.6% of all complaints.
- "Managing an account" is the single largest reported issue (24.17%).
- 96.06% of valid records have a timely response (1,494 In-progress records excluded).

## Recommendations
- Investigate the concentration of complaints in checking/savings accounts.
- Review the complaint-forwarding tail (max 275 days) for specific products like student loans.
- Clearly publish the timely-response denominator to maintain stakeholder trust.

## Tools
Power Query, Power BI, DAX, Python (pandas), Excel.

## Limitations
Complaints are consumer-reported allegations, not adjudicated facts. Forwarding interval ≠ resolution time. 2023 data only covers Jan–Aug.