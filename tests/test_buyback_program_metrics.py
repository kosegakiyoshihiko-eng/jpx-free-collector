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
print("PASS: utilization, remaining limits, unknown handling, over-limit flags, planned/actual separation")
