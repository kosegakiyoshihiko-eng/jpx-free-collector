#!/usr/bin/env python3
"""Build issuer-code and observed-name alias candidates from TDnet event rows.

Important: the 5th character is a reserve code, not universally disposable.
Only codes matching 4-character issuer code + reserve '0' are mapped to a
4-character common-share display-code candidate. The original 5-char code is
always preserved. This script does not claim that J-Quants/JPX historical
issuer-master verification has been performed.
"""
from __future__ import annotations
import argparse, csv, json, re
from collections import defaultdict, Counter
from datetime import datetime
from pathlib import Path

MARKET_PREFIX = re.compile(r"^(?P<prefix>[ＧＪＭＰＳ])(?P<separator>[－\- ])")

def parse_dt(s: str) -> datetime:
    return datetime.fromisoformat(s.strip())

def classify_name(name: str) -> str:
    return "market_segment_prefix_candidate" if MARKET_PREFIX.match(name or "") else "unclassified_name_variant"

def build(input_csv: Path, master_out: Path, alias_out: Path, duplicate_out: Path) -> dict:
    by_code=defaultdict(list)
    with input_csv.open(encoding="utf-8-sig",newline="") as f:
        for row in csv.DictReader(f):
            code=(row.get("company_code") or "").strip().upper()
            if not code:
                continue
            row["_dt"]=parse_dt(row["publication_datetime"])
            by_code[code].append(row)

    master_rows=[]; alias_rows=[]
    for code,rows in sorted(by_code.items()):
        rows.sort(key=lambda r:(r["_dt"],str(r.get("disclosure_id") or r.get("id") or "")))
        valid=bool(re.fullmatch(r"[0-9A-Z]{4}0",code))
        names=Counter((r.get("company_name") or "").strip() for r in rows)
        master_rows.append({
            "source_code_5":code,
            "display_code_candidate_4":code[:4] if valid else "",
            "issuer_key_candidate":("JPX-ISSUER-"+code[:4]) if valid else "",
            "security_type_candidate":"ordinary_share_reserve_code_0" if valid else "manual_review",
            "mapping_status":"format_rule_candidate_not_historical_master_verified" if valid else "manual_review_required",
            "event_count":len(rows),
            "first_observed_disclosure":rows[0]["_dt"].isoformat(sep=" "),
            "last_observed_disclosure":rows[-1]["_dt"].isoformat(sep=" "),
            "name_variant_count":len(names),
            "name_variants":" | ".join(sorted(names))
        })
        for name,count in sorted(names.items()):
            subset=[r["_dt"] for r in rows if (r.get("company_name") or "").strip()==name]
            alias_rows.append({
                "source_code_5":code,
                "display_code_candidate_4":code[:4] if valid else "",
                "observed_company_name":name,
                "first_observed_at":min(subset).isoformat(sep=" "),
                "last_observed_at":max(subset).isoformat(sep=" "),
                "disclosure_count":count,
                "name_pattern":classify_name(name),
                "legal_name_effective_date":"unknown",
                "legal_name_change_confirmed":False
            })

    month_groups=defaultdict(list)
    for code,rows in by_code.items():
        for row in rows:
            month=row["_dt"].strftime("%Y-%m")
            month_groups[(code,month)].append(row)
    duplicate_rows=[]
    for (code,month),rows in sorted(month_groups.items()):
        names={r.get("company_name","") for r in rows}
        if len(rows)>1 and len(names)>1:
            for row in sorted(rows,key=lambda r:(r["_dt"],str(r.get("disclosure_id") or r.get("id") or ""))):
                duplicate_rows.append({
                    "company_code":code,"display_code_candidate_4":code[:4] if re.fullmatch(r"[0-9A-Z]{4}0",code) else "",
                    "event_month":month,"disclosure_id":row.get("disclosure_id") or row.get("id"),
                    "publication_datetime":row["publication_datetime"],
                    "company_name":row.get("company_name",""),"event_type":row.get("event_type",""),
                    "title":row.get("title",""),"document_url":row.get("document_url","")
                })

    def write(path,rows):
        path.parent.mkdir(parents=True,exist_ok=True)
        fields=list(rows[0]) if rows else []
        with path.open("w",encoding="utf-8-sig",newline="") as f:
            if fields:
                w=csv.DictWriter(f,fieldnames=fields);w.writeheader();w.writerows(rows)
    write(master_out,master_rows);write(alias_out,alias_rows);write(duplicate_out,duplicate_rows)
    return {
      "issuer_codes":len(master_rows),
      "all_codes_5char_reserve_zero":all(bool(re.fullmatch(r"[0-9A-Z]{4}0",r["source_code_5"])) for r in master_rows),
      "display_code_candidates":sum(bool(r["display_code_candidate_4"]) for r in master_rows),
      "name_alias_rows":len(alias_rows),
      "issuers_with_multiple_observed_names":sum(r["name_variant_count"]>1 for r in master_rows),
      "multi_name_company_month_event_rows":len(duplicate_rows),
      "warning":"Code and name mapping are candidates until checked against effective-dated official master and corporate-action records."
    }

def main():
    p=argparse.ArgumentParser()
    p.add_argument("--input",type=Path,required=True)
    p.add_argument("--master-out",type=Path,required=True)
    p.add_argument("--alias-out",type=Path,required=True)
    p.add_argument("--duplicate-out",type=Path,required=True)
    a=p.parse_args()
    print(json.dumps(build(a.input,a.master_out,a.alias_out,a.duplicate_out),ensure_ascii=False,indent=2))
if __name__=="__main__":main()
