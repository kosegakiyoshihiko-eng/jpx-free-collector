import pathlib, sys, json
sys.path.insert(0,"scripts")
from extract_buyback_events import extract_event
from classify_buyback_disclosures import classify

ROOT=pathlib.Path("buyback_holdout")
rows=json.loads((ROOT/"holdout_results.json").read_text(encoding="utf-8"))
cases={
 "1302068":{"event":"tostnet_announcement","planned_shares":997700,"planned_amount":1799850800},
 "1302070":{"event":"tostnet_announcement","planned_shares":54000,"planned_amount":119340000},
 "1302071":{"event":"tostnet_announcement","planned_shares":500000,"planned_amount":564500000},
 "1302005":{"event":"tostnet_announcement","planned_shares":180000,"planned_amount":112140000},
 "1301904":{"event":"issuer_tender_offer_result","actual_shares":2700000,"actual_amount":None,"review_required":True},
 "1301848":{"event":"ordinary_market_buyback","actual_shares":85900,"actual_amount":46077800},
 "1301012":{"event":"ordinary_market_buyback","actual_shares":230500,"actual_amount":19421200},
 "1300645":{"event":"ordinary_market_buyback","actual_shares":9200,"actual_amount":39866500},
 "1302096":{"event":"correction_disclosure","no_actual":True},
 "1300991":{"event":"correction_disclosure","no_actual":True}
}
for doc_id,expected in cases.items():
    text=(ROOT/(doc_id+".txt")).read_text(encoding="utf-8")
    row=next(x for x in rows if str(x["id"])==doc_id)
    title=row["title"]
    event=extract_event(title,text)
    cls=classify(title,text)
    assert event["event_type"]==expected["event"],(doc_id,event,cls)
    if "planned_shares" in expected:
        assert event["execution_status"]=="planned_only",(doc_id,event)
        assert event["planned_shares"] and event["planned_shares"]["value"]==expected["planned_shares"],(doc_id,event)
        assert event["planned_amount_yen"] and event["planned_amount_yen"]["value"]==expected["planned_amount"],(doc_id,event)
        assert event["actual_shares"] is None and event["actual_amount_yen"] is None,(doc_id,event)
    if "actual_shares" in expected:
        assert event["actual_shares"] and event["actual_shares"]["value"]==expected["actual_shares"],(doc_id,event)
        if expected["actual_amount"] is not None:
            assert event["actual_amount_yen"] and event["actual_amount_yen"]["value"]==expected["actual_amount"],(doc_id,event)
        else:
            assert event["actual_amount_yen"] is None and event["review_required"],(doc_id,event)
    if expected.get("no_actual"):
        assert event["actual_shares"] is None and event["actual_amount_yen"] is None,(doc_id,event)
        assert cls["event_type"]==expected["event"],(doc_id,cls)
print("PASS: 10 additional edge-case source PDFs; planned/actual, unit variants, change/correction and incomplete tender result")
