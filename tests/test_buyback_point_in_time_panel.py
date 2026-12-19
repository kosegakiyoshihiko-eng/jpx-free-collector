import csv,importlib.util,pathlib,tempfile
s=importlib.util.spec_from_file_location("panel","scripts/build_buyback_point_in_time_panel.py");m=importlib.util.module_from_spec(s);s.loader.exec_module(m)
assert m.normalize_code("52800")=="5280" and m.normalize_code("A1230")=="A1230"
assert m.classify_title("自己株取得に係る事項の決定に関するお知らせ")=="resolution_candidate"
assert m.classify_title("自己株式（普通株式）取得にかかる事項の決定に関するお知らせ")=="resolution_candidate"
assert m.classify_title("自己株式の取得及び自己株式の公開買付けに関するお知らせ")=="resolution_candidate"
assert m.classify_title("自己株式の公開買付けの結果に関するお知らせ")=="tender_offer_result"
with tempfile.TemporaryDirectory() as td:
 root=pathlib.Path(td);inp=root/"all.csv";co=root/"cohort.csv";ev=root/"events.csv";mo=root/"monthly.csv";dense=root/"monthly_dense.csv"
 fields=["id","publication_datetime","company_code","company_name","title","document_url"]
 rows=[
 ["1","2022-01-01 10:00:00","12340","Issuer A Old","自己株式取得に係る事項の決定に関するお知らせ","u1"],
 ["2","2022-02-01 10:00:00","12340","Issuer A Old","自己株式の取得状況に関するお知らせ","u2"],
 ["3","2022-03-01 10:00:00","12340","Issuer A New","自己株式の取得状況に関するお知らせ","u3"],
 ["4","2022-03-02 10:00:00","12340","Issuer A New","ToSTNeT-3による自己株式の取得結果に関するお知らせ","u4"],
 ["5","2022-01-01 10:00:00","56780","Issuer B","自己株式取得に係る事項の決定に関するお知らせ","u5"],
 ["6","2022-02-01 10:00:00","56780","Issuer B","自己株式の取得状況に関するお知らせ","u6"],
 ["7","2022-01-01 10:00:00","90120","Issuer C","Ｅ種優先株式（自己株式）に係る金銭対価の取得条項の行使による取得完了","u7"],
 ["8","2022-01-01 10:00:00","34560","Issuer D","候補母集団に含まれるがローカル分類語にない開示","u8"],
 ["9","2022-01-02 10:00:00","90720","ニッコンＨＤ","自己株取得に係る事項の決定に関するお知らせ","u9"],
 ["10","2022-01-02 10:00:00","93630","大運","自己株取得に係る事項の決定に関するお知らせ","u10"],
 ["11","2022-01-02 10:00:00","37600","ケイブ","自己株取得に係る事項の決定に関するお知らせ","u11"],
 ["12","2022-01-02 10:00:00","72130","レシップＨＤ","自己株取得に係る事項の決定に関するお知らせ","u12"],
 ["13","2022-02-02 10:00:00","12340","Issuer A Old","自己株式の取得状況に関するお知らせ","u13"],
 ["14","2024-05-10 13:00:00","83990","琉球銀行","自己株式（普通株式）取得にかかる事項の決定に関するお知らせ","u14"],
 ["15","2024-05-24 13:00:00","83990","琉球銀行","自己株式（普通株式）の取得状況及び取得終了に関するお知らせ","u15"]]
 with inp.open("w",encoding="utf-8-sig",newline="") as f:w=csv.writer(f);w.writerow(fields);w.writerows(rows)
 result=m.build_panels(inp,co,ev,mo,dense_monthly_csv=dense,cutoff_month="2022-03")
 with co.open(encoding="utf-8-sig",newline="") as f:c=list(csv.DictReader(f))
 with ev.open(encoding="utf-8-sig",newline="") as f:e=list(csv.DictReader(f))
 with mo.open(encoding="utf-8-sig",newline="") as f:months=list(csv.DictReader(f))
 with dense.open(encoding="utf-8-sig",newline="") as f:dense_months=list(csv.DictReader(f))
 assert result["event_rows"]==15 and result["input_rows_preserved"]==15 and result["unique_disclosure_ids"]==15
 assert result["candidate_universe_rows_in"]==15
 assert {x["disclosure_id"] for x in e}=={x[0] for x in rows}
 by_event={x["disclosure_id"]:x for x in e}
 assert by_event["8"]["event_type"]=="other_self_share_related"
 assert by_event["14"]["event_type"]=="resolution_candidate"
 assert by_event["15"]["event_type"]=="monthly_status_candidate"
 assert by_event["9"]["company_code"]=="9072"
 assert by_event["9"]["source_company_code"]=="90720"
 assert by_event["9"]["market_data_code"]=="90720"
 assert by_event["1"]["company_code"]=="1234" and by_event["1"]["market_data_code"]=="12340"
 assert {x["company_code"] for x in c}=={"1234","5678","9012","3456","9072","9363","3760","7213","8399"}
 by_cohort={x["company_code"]:x for x in c}
 assert by_cohort["9072"]["source_company_codes"]=="90720"
 assert by_cohort["9072"]["market_data_codes"]=="90720"
 assert all(x["cohort_usage"]=="descriptive_only_not_for_historical_backtest_selection" for x in c)
 jan=next(x for x in months if x["company_code"]=="1234" and x["event_month"]=="2022-01")
 feb=next(x for x in months if x["company_code"]=="1234" and x["event_month"]=="2022-02")
 mar=next(x for x in months if x["company_code"]=="1234" and x["event_month"]=="2022-03")
 assert int(jan["resolution_candidate_cumulative"])==1 and int(jan["monthly_status_candidate_cumulative"])==0
 assert int(feb["monthly_status_candidate_cumulative"])==2
 assert jan["availability_timestamp"]=="2022-01-31 23:59:59"
 assert jan["source_company_codes"]=="12340" and jan["market_data_codes"]=="12340"
 assert jan["company_name"]=="Issuer A Old"
 assert feb["company_name"]=="Issuer A Old"
 assert mar["company_name"]=="Issuer A New"
 assert mar["company_name_asof_timestamp"]=="2022-03-02 10:00:00"
 assert by_cohort["1234"]["company_name"]=="Issuer A Old"
 assert by_cohort["1234"]["observed_company_name_variants"]=="Issuer A New;Issuer A Old"
 assert all(x["availability_timestamp"]==x["publication_datetime"] for x in e)
 assert all(x["availability_timestamp_source"]=="Yanoshin third-party TDnet index" for x in e)
 assert all(x["availability_timestamp_verification_status"]=="not_independently_verified_against_official_TDnet_history" for x in e)
 assert jan["availability_timestamp_source"]=="derived month-end from third-party index publication_datetime"
 assert result["actual_execution_amounts_inferred"]==0
 # Dense panel covers every issuer-month from first observed candidate through
 # the last complete month, including months with no disclosure as explicit zeros.
 assert result["dense_monthly_cutoff"]=="2022-03"
 assert result["dense_issuer_month_rows"]==24
 dense_keys=[(x["company_code"],x["snapshot_month"]) for x in dense_months]
 assert len(dense_keys)==len(set(dense_keys))==24
 b_mar=next(x for x in dense_months if x["company_code"]=="5678" and x["snapshot_month"]=="2022-03")
 assert b_mar["has_candidate_disclosure_month"]=="false"
 assert b_mar["candidate_event_count_month"]=="0"
 assert b_mar["candidate_event_count_cumulative"]=="2"
 assert b_mar["monthly_status_candidate_monthly"]=="0"
 assert b_mar["monthly_status_candidate_cumulative"]=="1"
 assert b_mar["available_at"]=="2022-03-31 23:59:59"
 assert b_mar["month_complete"]=="true"
 # An event after the cutoff month is excluded from the dense panel.
 assert all(x["snapshot_month"]<="2022-03" for x in dense_months)
 assert all(x["company_name_asof_timestamp"]=="" or x["company_name_asof_timestamp"]<=x["available_at"] for x in dense_months)
print("PASS: every upstream candidate ID retained, source-time name history, sparse and dense month-end panels, explicit zero-event months, completed-month cutoff")
