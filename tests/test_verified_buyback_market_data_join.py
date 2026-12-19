import importlib.util
spec=importlib.util.spec_from_file_location("joiner","scripts/join_verified_buyback_to_market_data.py")
mod=importlib.util.module_from_spec(spec); spec.loader.exec_module(mod)

events=[
 {"disclosure_id":"e1","program_id":"p1","company_code":"12340","publication_datetime":"2026-06-08 15:30:00","period_actual_amount_yen":"100000000","amount_verified":"true"},
 {"disclosure_id":"e2","program_id":"p2","company_code":"12340","publication_datetime":"2026-06-08 15:30:00","period_actual_amount_yen":"999999999","amount_verified":"false"},
 {"disclosure_id":"e3","program_id":"p3","company_code":"12340","publication_datetime":"2026-06-08 15:30:00","period_actual_amount_yen":"","cumulative_actual_amount_yen":"500000000","amount_verified":"true"},
 {"disclosure_id":"e4","program_id":"p4","company_code":"5678","market_data_code":"56780","publication_datetime":"2026-06-08 15:30:00","period_actual_amount_yen":"100000000","amount_verified":"true"},
 {"disclosure_id":"e5","program_id":"p5","company_code":"99990","publication_datetime":"2026-06-08 15:30:00","period_actual_amount_yen":"100000000","amount_verified":"true"},
]
prices=[
 {"company_code":"12340","date":"2026-06-05","open":"100","close":"102","volume":"1000"},
 {"company_code":"12340","date":"2026-06-08","open":"102","close":"105","volume":"1200"},
 {"company_code":"12340","date":"2026-06-09","open":"106","close":"108","volume":"0"},
 {"company_code":"12340","date":"2026-06-10","open":"108","close":"110","volume":"1500"},
 {"company_code":"5678","date":"2026-06-05","open":"100","close":"102","volume":"1000"},
 {"company_code":"5678","date":"2026-06-09","open":"106","close":"108","volume":"0"},
 {"company_code":"5678","date":"2026-06-10","open":"108","close":"110","volume":"1500"},
 {"company_code":"99990","date":"2026-06-09","open":"100","close":"100","volume":"0"},
]
valuations=[
 {"company_code":"12340","date":"2026-06-05","market_cap_million_yen":"100000"},
 {"company_code":"12340","date":"2026-06-08","market_cap_million_yen":"200000"},
 {"company_code":"5678","date":"2026-06-05","market_cap_million_yen":"100000"},
 {"company_code":"99990","date":"2026-06-05","market_cap_million_yen":"100000"},
]
out=mod.build_join(events,prices,valuations)
assert out[0]["status"]=="joined"
assert out[0]["market_cap_asof_date"]=="2026-06-05"  # never same-day valuation
assert out[0]["market_cap_yen"]==100000000000
assert out[0]["market_cap_source"]=="J-Quants /equities/valuation MktCap (million yen)"
assert out[0]["market_cap_update_time_estimate_jst"]=="2026-06-05 16:30:00"
assert out[0]["market_cap_availability_status"]=="PRIOR_SESSION_CLOSE_ESTIMATED_AVAILABLE_BEFORE_EVENT_DATE"
assert abs(out[0]["buyback_amount_to_market_cap"]-0.001)<1e-12
assert out[0]["entry_date"]=="2026-06-10"  # skips zero-volume next session
assert out[0]["entry_policy"]=="next_issuer_session_with_positive_volume_daily_bar_conservative"
assert out[0]["entry_executability_status"]=="POSITIVE_VOLUME_DAILY_BAR_PROXY_NOT_ACTUAL_ORDER_EXECUTION"
assert "daily-bar proxy" in out[0]["entry_rule"]
assert out[1]["status"]=="excluded_amount_unverified"
assert out[2]["status"]=="excluded_incremental_amount_missing"  # cumulative total not reused
assert out[3]["status"]=="joined"
assert out[3]["company_code"]=="5678" and out[3]["market_data_code"]=="56780"
assert out[3]["market_cap_asof_date"]=="2026-06-05"
assert out[3]["entry_date"]=="2026-06-10"  # 4-digit source code normalized to 5-digit market key
assert out[4]["status"]=="missing_next_session_executable_daily_bar"
assert out[4]["entry_executability_status"]=="NO_POST_EVENT_BAR_WITH_POSITIVE_OPEN_AND_VOLUME"

# Duplicate price keys must fail closed.
try:
    mod.build_join(events[:1],prices+[prices[-1]],valuations)
except ValueError as e:
    assert "duplicate price key" in str(e)
else:
    raise AssertionError("duplicate market-price key was not rejected")
print("PASS: lagged market cap, next-session entry, incremental-only amount, unverified exclusion, duplicate rejection")
