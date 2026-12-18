import csv, hashlib, json, pathlib, sys
p = pathlib.Path("output/jpx_investor_types.csv")
rows = list(csv.DictReader(p.open(encoding="utf-8-sig", newline="")))
if not rows:
    raise SystemExit("FAIL: no data rows")

EXPECTED = {
    "Proprietary Cash", "Proprietary Margin",
    "Individuals Cash", "Individuals Margin",
    "Foreigners Institutions", "Foreigners Individuals",
    "Securities Cos.", "Investment Trusts", "Business Cos.",
    "Other Cos.", "Life & Non-Life", "City & Regional BK",
    "Trust BK", "Other Financials",
}
keys, weeks, errors = set(), set(), []
tokyo_rows = {}
for i, r in enumerate(rows, start=2):
    key = (r["WeekStart"], r["Market"], r["Investor"])
    if key in keys:
        errors.append(f"duplicate key at row {i}: {key}")
    keys.add(key)
    if r["Market"] == "Tokyo & Nagoya":
        weeks.add(r["WeekStart"])
        tokyo_rows.setdefault(r["WeekStart"], set()).add(r["Investor"])
    try:
        s = int(r["Sales_thousand_yen"])
        b = int(r["Purchases_thousand_yen"])
        bal = int(r["Balance_thousand_yen"])
        total = int(r["Total_thousand_yen"])
        if bal != b-s:
            errors.append(f"balance mismatch at row {i}")
        if total != b+s:
            errors.append(f"total mismatch at row {i}")
    except Exception as e:
        errors.append(f"numeric parse error at row {i}: {e}")

for week, investors in tokyo_rows.items():
    if investors != EXPECTED:
        errors.append(f"Tokyo & Nagoya investor coverage mismatch for {week}: missing={sorted(EXPECTED-investors)}, extra={sorted(investors-EXPECTED)}")

business = {r["WeekStart"] for r in rows if r["Market"]=="Tokyo & Nagoya" and r["Investor"]=="Business Cos."}
foreign_inst = {r["WeekStart"] for r in rows if r["Market"]=="Tokyo & Nagoya" and r["Investor"]=="Foreigners Institutions"}
foreign_ind = {r["WeekStart"] for r in rows if r["Market"]=="Tokyo & Nagoya" and r["Investor"]=="Foreigners Individuals"}
if business != weeks:
    errors.append(f"Business Cos. coverage differs: {len(business)} vs {len(weeks)}")
if foreign_inst != weeks or foreign_ind != weeks:
    errors.append(f"Foreigners subgroup coverage differs: institutions={len(foreign_inst)}, individuals={len(foreign_ind)}, weeks={len(weeks)}")

m = json.loads(pathlib.Path("output/manifest.json").read_text(encoding="utf-8"))
m["validation"] = {
    "status":"PASS" if not errors else "FAIL",
    "rows":len(rows),
    "tokyo_nagoya_weeks":len(weeks),
    "business_cos_weeks":len(business),
    "foreigners_institution_weeks":len(foreign_inst),
    "foreigners_individual_weeks":len(foreign_ind),
    "expected_investor_groups_per_week":len(EXPECTED),
    "errors":errors[:100],
}
pathlib.Path("output/manifest.json").write_text(json.dumps(m,ensure_ascii=False,indent=2),encoding="utf-8")
digest = hashlib.sha256(p.read_bytes()).hexdigest()
pathlib.Path("output/sha256.txt").write_text(f"{digest}  jpx_investor_types.csv\\n",encoding="utf-8")
print(json.dumps(m["validation"],ensure_ascii=False,indent=2))
if errors:
    sys.exit(1)
