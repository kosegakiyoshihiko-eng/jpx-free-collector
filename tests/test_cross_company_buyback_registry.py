import csv
from pathlib import Path

path=Path("data/cross_company_verified_program_registry_20261219.csv")
with path.open(encoding="utf-8-sig",newline="") as f:
    rows=list(csv.DictReader(f))
assert len(rows)==21, len(rows)
ids=[r["program_id"] for r in rows]
assert len(ids)==len(set(ids))
# IA Group: shares verified independently; amount must remain unknown.
ia=next(r for r in rows if r["program_id"]=="BBP-IA-20220513")
assert ia["actual_shares"]=="19400"
assert ia["share_utilization_pct"]=="97.0000"
assert ia["actual_amount_yen"]=="" and ia["amount_utilization_pct"]==""
# Tokyo Marine 5/20: retain source discrepancy and split-adjusted share basis.
tm=next(r for r in rows if r["program_id"]=="BBP-TM-20260520")
assert tm["source_reconciliation_required"]=="true"
assert tm["limit_shares"]=="1950000000"
assert tm["actual_shares"]=="365413600"
assert tm["amount_utilization_pct"]=="100.0000"
# Nojima Nov program: zero is an observed no-purchase result, not missing.
no=next(r for r in rows if r["program_id"]=="BBP-NOJ-20261117")
assert no["actual_shares"]=="0" and no["actual_amount_yen"]=="0"
assert no["source_status"]=="issuer_pdf_and_edinet_status_verified"
# Seven new issuer-PDF/EDINET reviewed program records.
expected = {
    "BBP-DAISEKI-S-20240522": ("40000", "39825400"),
    "BBP-INABATA-20220805": ("600000", "1478796900"),
    "BBP-INABATA-20230512": ("1200000", "3386545300"),
    "BBP-RYUGIN-20240510": ("388600", "499918000"),
    "BBP-RYUGIN-20250514": ("443600", "499957100"),
    "BBP-KDDI-20260512": ("124927139", "299999849175"),
    "BBP-ATRAE-20260812": ("110900", "92823600"),
}
byid={r["program_id"]:r for r in rows}
for pid,(shares,amount) in expected.items():
    assert byid[pid]["actual_shares"]==shares
    assert byid[pid]["actual_amount_yen"]==amount
    assert byid[pid]["source_reconciliation_required"]=="false"
assert byid["BBP-KDDI-20260512"]["source_status"].endswith("mixed_tender_market")
assert byid["BBP-INABATA-20230512"]["resolution_date"]=="2023-02-08"
assert byid["BBP-RYUGIN-20250514"]["resolution_date"]=="2025-05-13"

# Every row with a known actual and limit has arithmetic-consistent ratios.
for r in rows:
    if r["actual_shares"] and r["limit_shares"]:
        pct=float(r["actual_shares"])/float(r["limit_shares"])*100
        assert abs(pct-float(r["share_utilization_pct"]))<0.001, r["program_id"]
    if r["actual_amount_yen"] and r["limit_amount_yen"]:
        pct=float(r["actual_amount_yen"])/float(r["limit_amount_yen"])*100
        assert abs(pct-float(r["amount_utilization_pct"]))<0.001, r["program_id"]
print("PASS: 21 program registry, unique IDs, field-level unknowns, seven new source-reviewed programs, source flags, split basis and arithmetic")
