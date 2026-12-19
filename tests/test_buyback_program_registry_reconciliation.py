import importlib.util

spec = importlib.util.spec_from_file_location(
    "registry_alias_audit", "scripts/reconcile_buyback_program_registries.py")
mod = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mod)

cross = mod.read_csv("data/cross_company_verified_program_registry_20261219.csv")
verified = mod.read_csv("data/verified_buyback_program_registry_yoshicon_ia.csv")
groups, aliases, variants, summary = mod.audit_aliases(cross, verified)

assert summary["source_rows"] == 21
assert summary["source_economic_groups"] == 14
assert summary["duplicate_source_rows"] == 7
assert summary["groups_with_multiple_source_ids"] == 7
assert summary["groups_with_source_variants"] == 4
assert len(aliases) == 21

by_key = {p["source_economic_key"]: p for p in groups}
tm = by_key["87660|2026-03-23"]
assert tm["source_registry_rows"] == 2
assert tm["company_code_normalized"] == "87660"
assert "actual_asof" not in tm["source_variant_fields"]
assert "status" in tm["source_variant_fields"]
assert tm["actual_asof"] != "" and tm["status"] == ""

yos = by_key["52800|2026-04-30"]
assert len(yos["source_program_ids"].split(";")) == 2
assert yos["source_variant_fields"] == "status"

groups2, _, _, _ = mod.audit_aliases(
    [{"program_id":"A","company_code":"130A0","company_name":"X","resolution_date":"2026-01-01"}],
    [])
assert groups2[0]["company_code_normalized"] == "130A0"

print("PASS: two partial registries: 21 source rows, 14 economic groups, 7 aliases, 2 source-variant groups")
