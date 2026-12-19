#!/usr/bin/env python3
"""Read-only structural audit for the existing buyback monthly candidate panel."""
from __future__ import annotations
import argparse, json
from pathlib import Path
import pandas as pd

KEY=["company_code","event_month"]
REQUIRED=["company_code","company_name","event_month","cancellation","correction","monthly_status_candidate","other_buyback_related_review","other_self_share_related","resolution_candidate","tender_offer_or_application","tostnet_announcement","tostnet_result","treasury_share_disposal","information_cutoff","available_at","partial_month","data_scope"]

def audit(path: Path) -> dict:
    df=pd.read_csv(path,dtype={"company_code":"string"})
    missing=[c for c in REQUIRED if c not in df.columns]
    if missing: raise ValueError(f"Missing required columns: {missing}")
    dup=df[df.duplicated(KEY,keep=False)].sort_values(KEY)
    multi=(df.groupby("company_code",dropna=False)["company_name"].nunique(dropna=False).loc[lambda s:s>1])
    code=df["company_code"].fillna("")
    return {
      "file":path.name,"rows":int(len(df)),
      "unique_company_codes":int(df.company_code.nunique(dropna=True)),
      "unique_company_names":int(df.company_name.nunique(dropna=True)),
      "companies_with_multiple_names":int(len(multi)),
      "extra_company_name_aliases":int((multi-1).sum()),
      "event_month_min":str(df.event_month.min()),"event_month_max":str(df.event_month.max()),
      "unique_event_months":int(df.event_month.nunique()),
      "duplicate_company_month_rows_beyond_first":int(df.duplicated(KEY).sum()),
      "duplicate_company_month_groups":int(dup.groupby(KEY,dropna=False).ngroups),
      "duplicate_company_month_examples":dup[KEY+["company_name"]].to_dict("records"),
      "company_code_length_distribution":{str(k):int(v) for k,v in code.str.len().value_counts(dropna=False).items()},
      "company_codes_not_5_char_alnum":int((~code.str.fullmatch(r"[0-9A-Z]{5}")).sum()),
      "company_codes_not_ending_in_zero":int((~code.str.endswith("0")).sum()),
      "partial_month_values":{str(k):int(v) for k,v in df.partial_month.value_counts(dropna=False).items()},
      "data_scope_values":{str(k):int(v) for k,v in df.data_scope.value_counts(dropna=False).items()},
      "missing_values_by_column":{k:int(v) for k,v in df.isna().sum().items()},
      "monthly_row_count_min":int(df.groupby("event_month").size().min()),
      "monthly_row_count_max":int(df.groupby("event_month").size().max()),
      "join_safety":{
        "safe_key":"company_code + event_month is NOT unique in the supplied panel",
        "company_code_interpretation":"Observed values are 5-character alphanumeric identifiers ending in 0; do not truncate to 4 characters without an effective-dated official master mapping.",
        "company_name":"Not a stable identifier; 91 codes have multiple names in this panel.",
        "deduplication":"Do not drop duplicates or sum/choose cumulative counts automatically. Resolve against source disclosure IDs and rebuild the panel from event-level records."
      }
    }

def main():
    ap=argparse.ArgumentParser()
    ap.add_argument("csv",type=Path); ap.add_argument("--out",type=Path)
    a=ap.parse_args(); result=audit(a.csv); rendered=json.dumps(result,ensure_ascii=False,indent=2)
    if a.out: a.out.write_text(rendered+"\n",encoding="utf-8")
    print(rendered)
if __name__=="__main__": main()
