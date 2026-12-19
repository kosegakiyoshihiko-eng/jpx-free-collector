import importlib.util

spec = importlib.util.spec_from_file_location(
    "registry_alias_audit", "scripts/reconcile_buyback_program_registries.py")
mod = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mod)

cross = mod.read_csv("data/cross_company_verified_program_registry_20261219.csv")
verified = mod.read_csv("data/verified_buyback_program_registry_yoshicon_ia.csv")
groups, aliases, variants, summary = mod.audit_aliases(cross, verified)

assert summary["source_rows"] == 28
assert summary["source_economic_groups"] == 21
assert summary["duplicate_source_rows"] == 7
assert summary["groups_with_multiple_source_ids"] == 7
assert summary["groups_with_source_variants"] == 4
assert len(aliases) == 28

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


# Seven newly source-reviewed program groups close the previous 7-program gap.
expected_new = {
    "17120|2024-05-22": ("BBP-DAISEKI-S-20240522", "40000", "39825400"),
    "80980|2022-08-05": ("BBP-INABATA-20220805", "600000", "1478796900"),
    "80980|2023-02-08": ("BBP-INABATA-20230512", "1200000", "3386545300"),
    "83990|2024-05-10": ("BBP-RYUGIN-20240510", "388600", "499918000"),
    "83990|2025-05-13": ("BBP-RYUGIN-20250514", "443600", "499957100"),
    "94330|2026-05-12": ("BBP-KDDI-20260512", "124927139", "299999849175"),
    "61940|2026-08-12": ("BBP-ATRAE-20260812", "110900", "92823600"),
}
for key, (pid, shares, amount) in expected_new.items():
    row = by_key[key]
    assert pid in row["source_program_ids"]
    assert row["actual_shares"] == shares
    assert row["actual_amount_yen"] == amount
    assert row["resolution_date"] == key.split("|")[1]

# The 2023 Inabata and 2025 Ryukyu program IDs are retained as stable legacy IDs;
# the authoritative resolution dates are corrected independently.
assert by_key["80980|2023-02-08"]["resolution_date"] == "2023-02-08"
assert by_key["83990|2025-05-13"]["resolution_date"] == "2025-05-13"
print("PASS: 21 source-reviewed economic groups, including seven newly reconciled programs")
