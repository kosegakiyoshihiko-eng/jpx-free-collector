import importlib.util
spec=importlib.util.spec_from_file_location("pit_panel","scripts/build_buyback_market_data_join.py")
mod=importlib.util.module_from_spec(spec); spec.loader.exec_module(mod)
rows=[
 {"publication_datetime":"2026-10-31 15:00:00","company_code":"12340","company_name":"A","event_type":"monthly_status"},
 {"publication_datetime":"2026-11-30 15:00:00","company_code":"12340","company_name":"A","event_type":"monthly_status"},
 {"publication_datetime":"2026-12-01 09:00:00","company_code":"12340","company_name":"A","event_type":"resolution"},
 {"publication_datetime":"2026-12-18 15:00:00","company_code":"56780","company_name":"B","event_type":"resolution"},
]
# As of Dec 19, December is incomplete and must be excluded from month-end panel.
out=mod.build_panel(rows,"2026-12-19T23:59:59")
assert [r["event_month"] for r in out]==["2026-10","2026-11"]
assert all(r["available_at"].endswith("23:59:59") for r in out)
# As of Dec 31, December is completed and may enter the panel.
out2=mod.build_panel(rows,"2026-12-31T23:59:59")
assert [r["event_month"] for r in out2]==["2026-10","2026-11","2026-12","2026-12"]
assert out2[2]["resolution_cum_count"]==1
assert out2[3]["resolution_cum_count"]==1
assert out2[2]["company_code"]=="12340" and out2[3]["company_code"]=="56780"
assert "not_confirmed_execution_amounts" in out2[-1]["data_scope"]
print("PASS: current incomplete month excluded; completed month enters only after month end; no execution-value claims")
