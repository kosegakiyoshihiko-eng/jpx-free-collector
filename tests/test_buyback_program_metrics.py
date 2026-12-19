import importlib.util

spec=importlib.util.spec_from_file_location("metrics","scripts/calculate_buyback_program_metrics.py")
mod=importlib.util.module_from_spec(spec); spec.loader.exec_module(mod)

base={
 "limit_shares":"200000","limit_amount_yen":"300000000",
 "actual_shares":"194800","actual_amount_yen":"299996300",
 "period_start":"2024-05-07","actual_asof":"2025-03-21",
 "source_level":"issuer PDF","status":"completed"
}
r=mod.calculate(base)
assert r["actuals_verified"] is True
assert r["share_utilization_pct_calc"]==97.4
assert r["amount_utilization_pct_calc"]==99.9988
assert r["remaining_shares_calc"]==5200
assert r["remaining_amount_yen_calc"]==3700
assert r["amount_limit_exceeded"] is False

# Missing actuals must stay unknown, even when limits are present.
u=mod.calculate({**base,"actual_shares":"","actual_amount_yen":"",
                 "source_level":"issuer resolution page; actual_totals_unverified"})
assert u["actuals_verified"] is False
assert u["share_utilization_pct_calc"] is None
assert u["amount_utilization_pct_calc"] is None
assert u["average_actual_amount_per_month_yen"] is None

# A source-verified actual exceeding a limit must be surfaced, never silently clipped.
x=mod.calculate({**base,"actual_amount_yen":"310000000"})
assert x["amount_limit_exceeded"] is True and x["metric_review_required"] is True

# Planned amounts are not read as actuals.
p=mod.calculate({**base,"actual_shares":"","actual_amount_yen":"",
                 "planned_shares":"200000","planned_amount_yen":"300000000",
                 "source_level":"issuer PDF; monthly_actuals_unverified"})
assert p["actuals_verified"] is False and p["amount_utilization_pct_calc"] is None
# Share count can be independently verified from a statutory annual report while
# the corresponding yen amount remains unverified. Calculate only the supported metric.
share_only=mod.calculate({**base,"limit_shares":"20000","limit_amount_yen":"80000000","actual_shares":"19400","actual_amount_yen":"",
                          "period_start":"2022-05-16","actual_asof":"2022-09-30",
                          "source_level":"issuer EDINET annual report; actual_shares_verified; actual_amount_unverified"})
assert share_only["shares_verified"] is True
assert share_only["amount_verified"] is False
assert share_only["share_utilization_pct_calc"]==97.0
assert share_only["remaining_shares_calc"]==600
assert share_only["amount_utilization_pct_calc"] is None
assert share_only["average_actual_shares_per_month"] is not None
assert share_only["average_actual_amount_per_month_yen"] is None
assert share_only["actuals_verified"] is False and share_only["metric_review_required"] is True

print("PASS: utilization, independent field verification, unknown handling, over-limit flags, planned/actual separation")

# Source reconciliation issues do not erase a disclosed actual, but keep the
# derived metric under review until the cross-source difference is explained.
recon=mod.calculate({**base,"source_level":"issuer TDnet completion notice; source_reconciliation_required: EDINET 10/31 report differs"})
assert recon["actuals_verified"] is True
assert recon["amount_utilization_pct_calc"]==99.9988
assert recon["source_reconciliation_required"] is True
assert recon["metric_review_required"] is True
print("PASS: source reconciliation flag preserves disclosed actuals and requires review")
