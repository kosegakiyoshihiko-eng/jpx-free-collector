import importlib.util

spec=importlib.util.spec_from_file_location("normalizer","scripts/normalize_buyback_monthly_share_basis.py")
mod=importlib.util.module_from_spec(spec); spec.loader.exec_module(mod)
rows=[
 {"program_id":"P1","monthly_shares":"585000","monthly_amount_yen":"4538592300","cumulative_shares":"585000","share_basis":"pre_split","split_ratio":"15","verification":"TDnet PDF body"},
 {"program_id":"P1","monthly_shares":"7984500","monthly_amount_yen":"63801883000","cumulative_shares":"8569500","share_basis":"pre_split","split_ratio":"15","verification":"TDnet PDF body"},
 {"program_id":"P1","monthly_shares":"175100400","monthly_amount_yen":"95327446320","cumulative_shares":"303642900","share_basis":"post_split","split_ratio":"15","verification":"TDnet PDF body; EDINET differs; source reconciliation required"},
 {"program_id":"P1","monthly_shares":"61770700","monthly_amount_yen":"36332078380","cumulative_shares":"365413600","share_basis":"post_split","split_ratio":"15","verification":"TDnet completion disclosure"},
]
out=mod.normalize(rows)
assert [r["monthly_shares_post_split_basis"] for r in out]==[8775000,119767500,175100400,61770700]
assert sum(r["monthly_shares_post_split_basis"] for r in out)==365413600
assert sum(int(r["monthly_amount_yen"]) for r in out)==200000000000
assert out[0]["average_monthly_purchase_price_yen"]==517.22
assert out[1]["average_monthly_purchase_price_yen"]==532.71
assert out[2]["source_reconciliation_required"]=="True"
assert out[3]["source_reconciliation_required"]=="False"
print("PASS: 15:1 split normalization, actual total reconciliation, monthly price, source discrepancy flag")
