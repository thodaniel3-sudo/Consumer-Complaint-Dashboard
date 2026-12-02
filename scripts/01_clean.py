"""
scripts/01_clean.py
===================
AnalystLab Africa — Week 4 Data Analytics Track
Project: Consumer Complaint Monitoring and Response Dashboard
Author: <YOUR NAME>
Purpose: Reproducible data cleaning, validation, and feature engineering
         for the Bank of America CFPB complaint dataset (2017–2023).

Reads:  data/original/Consumer_Complaints.xlsx  (sheet: Data)
Writes: data/processed/complaints_clean.parquet
        data/processed/complaints_clean.csv
        documentation/data_cleaning_log.csv

Rules enforced (from assignment):
- Original file is never modified.
- Complaint ID is the candidate primary key.
- Forwarding interval = date_received − date_submitted
  (CFPB referral time, NOT company response time).
- Blank "Timely response?" values are NOT converted to "No".
- Blank sub-issue / public response values are labelled meaningfully,
  not imputed as invented categories.
- First and last reporting months are flagged as partial periods.
"""

import os
import pandas as pd
import numpy as np

# ---------------------------------------------------------------------------
# 0. Paths
# ---------------------------------------------------------------------------
RAW_PATH   = "data/original/Consumer_Complaints.xlsx"
OUT_PARQ   = "data/processed/complaints_clean.parquet"
OUT_CSV    = "data/processed/complaints_clean.csv"
LOG_PATH   = "documentation/data_cleaning_log.csv"

# ---------------------------------------------------------------------------
# 1. Cleaning log helper
# ---------------------------------------------------------------------------
log_records = []

def log(field, issue, action, reason, affected):
    log_records.append({
        "field": field,
        "issue_identified": issue,
        "cleaning_action": action,
        "reason": reason,
        "affected_records": affected
    })

# ---------------------------------------------------------------------------
# 2. Load raw data — DO NOT MODIFY ORIGINAL
# ---------------------------------------------------------------------------
print("Loading raw dataset ...")
if not os.path.exists(RAW_PATH):
    raise FileNotFoundError(f"Missing file: {RAW_PATH}. "
                            f"Place the original Excel file there and re-run.")

xl = pd.ExcelFile(RAW_PATH)
print(f"Sheets found: {xl.sheet_names}")
if "Data" not in xl.sheet_names:
    raise ValueError("Worksheet 'Data' not found — check the source file.")

df = pd.read_excel(RAW_PATH, sheet_name="Data")
original_rows = len(df)
original_cols = list(df.columns)
log("worksheet", "Confirm sheet", "Loaded sheet 'Data'",
    "Assignment specification", original_rows)

print(f"Shape loaded: {df.shape}")

# ---------------------------------------------------------------------------
# 3. Standardise column names (keep a mapping)
# ---------------------------------------------------------------------------
COLUMN_MAP = {
    "Complaint ID":                 "complaint_id",
    "Submitted via":                "submitted_via",
    "Date submitted":               "date_submitted",
    "Date received":                "date_received",
    "State":                        "state",
    "Product":                      "product",
    "Sub-product":                  "sub_product",
    "Issue":                        "issue",
    "Sub-issue":                    "sub_issue",
    "Company public response":      "company_public_response",
    "Company response to consumer": "company_response",
    "Timely response?":             "timely_response",
}

missing_cols = [c for c in COLUMN_MAP if c not in df.columns]
if missing_cols:
    raise ValueError(f"Expected columns missing from file: {missing_cols}")

df = df.rename(columns=COLUMN_MAP)
log("all columns", "Mixed casing/spaces in headers",
    "Renamed to snake_case", "Consistency for code & DAX", len(COLUMN_MAP))

# ---------------------------------------------------------------------------
# 4. Date validation & conversion
# ---------------------------------------------------------------------------
for c in ["date_submitted", "date_received"]:
    before_na = df[c].isna().sum()
    df[c] = pd.to_datetime(df[c], errors="coerce")
    after_na = df[c].isna().sum()
    log(c, "Invalid or unparseable dates",
        "Coerced to NaT",
        "Prevent arithmetic errors",
        int(after_na - before_na))

# Range check (expected window: 2017-05-01 → 2023-08-28)
out_of_range = ((df["date_submitted"] < "2017-05-01") |
                (df["date_submitted"] > "2023-08-28")).sum()
log("date_submitted", "Records outside expected reporting window",
    "Flagged (not removed)", "Transparency — preserve raw evidence",
    int(out_of_range))

# ---------------------------------------------------------------------------
# 5. Categorical cleanup (trim + collapse whitespace)
# ---------------------------------------------------------------------------
CAT_COLS = ["submitted_via", "state", "product", "sub_product", "issue",
            "sub_issue", "company_public_response", "company_response",
            "timely_response"]

for c in CAT_COLS:
    df[c] = (df[c].astype("string")
                   .str.replace(r"\s+", " ", regex=True)
                   .str.strip())
log("categorical columns", "Whitespace / casing noise",
    "Trimmed and collapsed whitespace",
    "Prevent false duplicate categories", len(df))

# ---------------------------------------------------------------------------
# 6. Meaning-preserving handling of nulls
#    (NOT imputation — these labels are informative, not invented)
# ---------------------------------------------------------------------------
n_sub_prod_na = df["sub_product"].isna().sum()
df["sub_product"] = df["sub_product"].fillna("Not specified")
log("sub_product", "Blank values",
    "Labelled 'Not specified'",
    "Blank is informative; do not invent detail", int(n_sub_prod_na))

n_sub_issue_na = df["sub_issue"].isna().sum()
df["sub_issue"] = df["sub_issue"].fillna("Not specified")
log("sub_issue", "Blank values",
    "Labelled 'Not specified'",
    "Blank is informative; do not invent detail", int(n_sub_issue_na))

n_pub_na = df["company_public_response"].isna().sum()
df["company_public_response"] = df["company_public_response"].fillna(
    "No public response recorded")
log("company_public_response", "Blank values",
    "Labelled 'No public response recorded'",
    "Blank is NOT a response category", int(n_pub_na))

# Timely response: keep blanks as NULL, add validation flag
df["timely_response"] = df["timely_response"].str.title()  # Yes / No / <NA>
df["timely_valid"] = df["timely_response"].isin(["Yes", "No"])
n_timely_blank = df["timely_response"].isna().sum()
log("timely_response", "Blank values present",
    "Kept as NULL; added timely_valid flag",
    "Assignment: blanks tied to In-progress; must not be counted as 'No'",
    int(n_timely_blank))

# ---------------------------------------------------------------------------
# 7. Forwarding interval (CFPB receipt → company referral)
# ---------------------------------------------------------------------------
df["forward_days"] = (df["date_received"] - df["date_submitted"]).dt.days
n_negative = (df["forward_days"] < 0).sum()
log("forward_days", "Negative forwarding intervals",
    "Flagged (kept)", "Investigate, do not silently drop",
    int(n_negative))

# ---------------------------------------------------------------------------
# 8. Time features
# ---------------------------------------------------------------------------
df["year"]       = df["date_submitted"].dt.year
df["month"]      = df["date_submitted"].dt.month
df["month_name"] = df["date_submitted"].dt.strftime("%b")
df["quarter"]    = "Q" + df["date_submitted"].dt.quarter.astype("Int64").astype(str)
df["month_year"] = df["date_submitted"].dt.to_period("M").astype(str)
log("date features", "—",
    "Created year / month / month_name / quarter / month_year",
    "Enable trend analysis", len(df))

# ---------------------------------------------------------------------------
# 9. Partial-period flag (first and last months are incomplete)
# ---------------------------------------------------------------------------
df["is_partial_period"] = (
    (df["date_submitted"] < "2017-06-01") |
    (df["date_submitted"] > "2023-07-31")
)
n_partial = int(df["is_partial_period"].sum())
log("partial periods", "First/last reporting months incomplete",
    "Flagged as is_partial_period",
    "Prevent misleading YoY on partial periods", n_partial)

# ---------------------------------------------------------------------------
# 10. Save outputs
# ---------------------------------------------------------------------------
os.makedirs("data/processed", exist_ok=True)
os.makedirs("documentation", exist_ok=True)

df.to_parquet(OUT_PARQ, index=False)
df.to_csv(OUT_CSV, index=False)
pd.DataFrame(log_records).to_csv(LOG_PATH, index=False)

# ---------------------------------------------------------------------------
# 11. Console summary
# ---------------------------------------------------------------------------
print("\n================ CLEANING SUMMARY ================")
print(f"Rows in:                {original_rows}")
print(f"Rows out:               {len(df)}")
print(f"Columns in / out:       {len(original_cols)} / {df.shape[1]}")
print(f"Duplicate complaint IDs:{df['complaint_id'].duplicated().sum()}")
print(f"Negative forward days:  {n_negative}")
print(f"Blank timely responses: {n_timely_blank}")
print(f"Partial-period records: {n_partial}")
print(f"Cleaned Parquet:        {OUT_PARQ}")
print(f"Cleaned CSV:            {OUT_CSV}")
print(f"Cleaning log:           {LOG_PATH}")
print("==================================================")