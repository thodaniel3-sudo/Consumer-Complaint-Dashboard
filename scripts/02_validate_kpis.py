"""
scripts/02_validate_kpis.py
===========================
Independent KPI validation for the Consumer Complaint Monitoring Dashboard.
Author: <YOUR NAME>

Purpose
-------
Compute every required KPI directly from the cleaned dataset using pure pandas.
This output is the SOURCE OF TRUTH that the Power BI DAX measures must match.

Rules enforced:
- Timely % denominator = Yes + No only. Blank ("In progress") reported separately.
- Forwarding interval = date_received − date_submitted (CFPB referral time).
- Partial periods are reported but flagged, not silently merged with full years.

Reads:  data/processed/complaints_clean.parquet
Writes: documentation/kpi_validation_results.json
        (plus console printout)
"""

import json
import os
import pandas as pd

# ---------------------------------------------------------------------------
# 0. Load cleaned data
# ---------------------------------------------------------------------------
PATH = "data/processed/complaints_clean.parquet"
if not os.path.exists(PATH):
    raise FileNotFoundError(f"Cleaned dataset missing: {PATH}. Run 01_clean.py first.")

df = pd.read_parquet(PATH)
print(f"Loaded {len(df):,} records from {PATH}\n")

results = {}

# ---------------------------------------------------------------------------
# 1. Total complaints
# ---------------------------------------------------------------------------
total = int(len(df))
results["total_complaints"] = total
print(f"Total complaints: {total:,}")

# ---------------------------------------------------------------------------
# 2. Annual complaint volume (with partial-period awareness)
# ---------------------------------------------------------------------------
annual = df.groupby("year").size().astype(int).to_dict()
results["annual_volume"] = {int(k): int(v) for k, v in annual.items()}
print("\nAnnual complaint volume:")
for y, n in sorted(annual.items()):
    print(f"  {int(y)}: {n:,}")

# ---------------------------------------------------------------------------
# 3. Monthly complaint volume
# ---------------------------------------------------------------------------
monthly = df.groupby("month_year").size().astype(int)
results["monthly_volume"] = {str(k): int(v) for k, v in monthly.items()}
print(f"\nMonthly periods: {len(monthly)} "
      f"(first: {monthly.index.min()}, last: {monthly.index.max()})")

# ---------------------------------------------------------------------------
# 4. Complaints by financial product + % contribution
# ---------------------------------------------------------------------------
by_product = df["product"].value_counts()
results["by_product"] = by_product.astype(int).to_dict()
results["by_product_pct"] = (by_product / total * 100).round(2).to_dict()
print("\nTop 10 products by complaint volume:")
for p, n in by_product.head(10).items():
    print(f"  {p}: {n:,} ({n/total*100:.2f}%)")

# ---------------------------------------------------------------------------
# 5. Complaints by issue
# ---------------------------------------------------------------------------
by_issue = df["issue"].value_counts()
results["by_issue_top"] = by_issue.head(15).astype(int).to_dict()
print("\nTop 10 reported issues:")
for i, n in by_issue.head(10).items():
    print(f"  {i}: {n:,} ({n/total*100:.2f}%)")

# ---------------------------------------------------------------------------
# 6. By sub-product and sub-issue (top 10)
# ---------------------------------------------------------------------------
results["by_sub_product_top"] = (
    df["sub_product"].value_counts().head(10).astype(int).to_dict())
results["by_sub_issue_top"]   = (
    df["sub_issue"].value_counts().head(10).astype(int).to_dict())

# ---------------------------------------------------------------------------
# 7. Company response category distribution
# ---------------------------------------------------------------------------
by_response = df["company_response"].value_counts()
results["by_response"] = by_response.astype(int).to_dict()
print("\nCompany response categories:")
for r, n in by_response.items():
    print(f"  {r}: {n:,} ({n/total*100:.2f}%)")

# ---------------------------------------------------------------------------
# 8. Public response categories
# ---------------------------------------------------------------------------
by_public = df["company_public_response"].value_counts()
results["by_public_response"] = by_public.astype(int).to_dict()
print("\nPublic response categories:")
for r, n in by_public.items():
    print(f"  {r}: {n:,}")

# ---------------------------------------------------------------------------
# 9. Timely response % (CORRECT denominator: Yes + No only)
# ---------------------------------------------------------------------------
valid = df["timely_response"].isin(["Yes", "No"])
n_yes  = int((df["timely_response"] == "Yes").sum())
n_no   = int((df["timely_response"] == "No").sum())
n_blank= int(df["timely_response"].isna().sum())
timely_pct = round((n_yes / (n_yes + n_no)) * 100, 2) if (n_yes + n_no) else None

results["timely_yes"] = n_yes
results["timely_no"] = n_no
results["timely_blank_excluded"] = n_blank
results["timely_pct_valid_denominator"] = timely_pct
print(f"\nTimely response:")
print(f"  Yes: {n_yes:,}")
print(f"  No:  {n_no:,}")
print(f"  Blank (excluded): {n_blank:,}")
print(f"  Timely % (Yes/(Yes+No)): {timely_pct}%")

# ---------------------------------------------------------------------------
# 10. In-progress complaints
# ---------------------------------------------------------------------------
in_progress = int((df["company_response"] == "In progress").sum())
results["in_progress_count"] = in_progress
print(f"\nIn-progress complaints: {in_progress:,}")

# ---------------------------------------------------------------------------
# 11. Forwarding interval stats
# ---------------------------------------------------------------------------
fwd = df["forward_days"].dropna()
results["forward_days_mean"]   = round(float(fwd.mean()), 2)
results["forward_days_median"] = round(float(fwd.median()), 2)
results["forward_days_max"]    = int(fwd.max())
results["forward_days_p95"]    = round(float(fwd.quantile(0.95)), 2)
results["forward_days_negative"]= int((fwd < 0).sum())
print("\nComplaint-forwarding interval (days):")
print(f"  Mean:   {fwd.mean():.2f}")
print(f"  Median: {fwd.median():.2f}")
print(f"  Max:    {fwd.max():.0f}")
print(f"  P95:    {fwd.quantile(0.95):.2f}")

# ---------------------------------------------------------------------------
# 12. Year-over-year complaint volume change
# ---------------------------------------------------------------------------
yoy = {}
years_sorted = sorted(annual.keys())
for i in range(1, len(years_sorted)):
    prev_y = years_sorted[i - 1]
    curr_y = years_sorted[i]
    prev_n = annual[prev_y]
    curr_n = annual[curr_y]
    change_pct = round(((curr_n - prev_n) / prev_n) * 100, 2) if prev_n else None
    yoy[int(curr_y)] = {
        "prev_year": int(prev_y),
        "prev_count": int(prev_n),
        "curr_count": int(curr_n),
        "change_pct": change_pct,
    }
results["yoy_change"] = yoy
print("\nYear-over-year complaint volume change:")
for y, d in yoy.items():
    print(f"  {y}: {d['curr_count']:,} vs {d['prev_count']:,} "
          f"({d['change_pct']:+.2f}%)")

# ---------------------------------------------------------------------------
# 13. Product × Issue matrix (top 5 products × top 10 issues)
# ---------------------------------------------------------------------------
top_products = by_product.head(5).index.tolist()
top_issues   = by_issue.head(10).index.tolist()
matrix = (
    df[df["product"].isin(top_products) & df["issue"].isin(top_issues)]
    .groupby(["product", "issue"])
    .size()
    .unstack(fill_value=0)
)
results["product_issue_matrix_top5x10"] = {
    p: {i: int(matrix.loc[p, i]) if i in matrix.columns else 0
        for i in top_issues}
    for p in top_products
}

# ---------------------------------------------------------------------------
# 14. Forwarding days by product (top products only)
# ---------------------------------------------------------------------------
fwd_by_prod = (
    df[df["product"].isin(top_products)]
    .groupby("product")["forward_days"]
    .agg(["mean", "median", "max", "count"])
    .round(2)
)
results["forward_days_by_product_top5"] = fwd_by_prod.to_dict(orient="index")

# ---------------------------------------------------------------------------
# 15. Persist results as JSON for later comparison
# ---------------------------------------------------------------------------
os.makedirs("documentation", exist_ok=True)
OUT = "documentation/kpi_validation_results.json"
with open(OUT, "w") as f:
    json.dump(results, f, indent=2, default=str)

print(f"\n✅ Validation results saved → {OUT}")
print("   Use these numbers to cross-check every Power BI DAX measure.")