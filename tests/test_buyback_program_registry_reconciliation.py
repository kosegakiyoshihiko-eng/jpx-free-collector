import importlib.util

spec = importlib.util.spec_from_file_location(
    "registry_reconcile", "scripts/reconcile_buyback_program_registries.py")
mod = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mod)

cross = mod.read_csv("data/cross_company_verified_program_registry_20261219.csv")
verified = mod.read_csv("data/verified_buyback_program_registry_yoshicon_ia.csv")
programs, aliases, conflicts, summary = mod.reconcile(cross, verified)

assert summary["source_rows"] == 21
assert summary["canonical_programs"] == 14
assert summary["duplicate_source_rows"] == 7
assert summary["programs_with_multiple_source_ids"] == 7
assert len(aliases) == 21
assert summary["programs_with_source_conflicts"] == 2

by_id = {p["canonical_program_id"]: p for p in programs}
tm = by_id["BBP-8766-20260323"]
assert tm["source_registry_rows"] == 2
assert tm["company_code"] == "8766"
assert "actual_asof" in tm["source_conflict_fields"]
assert "status" in tm["source_conflict_fields"]
assert tm["actual_asof"] == "" and tm["status"] == ""

yos = by_id["BBP-5280-20260430"]
assert len(yos["source_program_ids"].split(";")) == 2
assert yos["source_conflict_fields"] == ""

# A five-digit code is not stripped unless its four-digit counterpart exists.
p, a, c, s = mod.reconcile(
    [{"program_id":"A","company_code":"130A0","company_name":"X","resolution_date":"2026-01-01"}],
    [])
assert p[0]["company_code"] == "130A0"

print("PASS: 21 source rows -> 14 canonical programs; 7 aliases deduplicated; 2 source conflicts preserved")
