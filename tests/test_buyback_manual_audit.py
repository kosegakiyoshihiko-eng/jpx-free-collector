import pathlib, sys
sys.path.insert(0, "scripts")
from parse_buyback_fields import parse
from extract_buyback_events import extract_event
from classify_buyback_disclosures import classify

ROOT=pathlib.Path("buyback_holdout")
# Ground truth manually transcribed from the original TDnet PDF pages.
# Each expected value is paired with the immutable TDnet document id.
goldens={
 "1302107":{"company":"牧野フライス","period_shares":236600,"period_amount":643042700,
            "cumulative_shares":2075000,"cumulative_amount":5915410500,
            "resolution_limit_shares":2075000,"resolution_limit_amount":6000000000},
 "1302091":{"company":"三井物産","period_shares":7041200,"period_amount":32654509581,
            "cumulative_shares":32893800,"cumulative_amount":160373023032,
            "resolution_limit_shares":80000000,"resolution_limit_amount":300000000000},
 "1301597":{"company":"八洲電機","event":"tostnet_result","actual_shares":60000,"actual_amount":162360000},
 "1301594":{"company":"テレビ東京HD","event":"tostnet_result","actual_shares":100000,"actual_amount":380500000},
 "1301820":{"company":"ADワークスグループ","event":"tostnet_result","actual_shares":6426700,"actual_amount":2499986300,
            "resolution_limit_shares":7000000,"resolution_limit_amount":2500000000},
 "1302059":{"company":"モリ工業","event":"tostnet_announcement","planned_shares":140000,"planned_amount":130000000,
            "resolution_limit_shares":380000,"resolution_limit_amount":300000000},
 "1301150":{"company":"CE HD","event":"issuer_tender_offer_result","actual_shares":2385800,"actual_amount":3581085800},
 "1301164":{"company":"artience","event":"issuer_tender_offer_result","actual_shares":10446988,"actual_amount":45789148404},
 "1301201":{"company":"NEC","event":"issuer_tender_offer_result","actual_shares":32559037,"actual_amount":112719386094,
            "resolution_limit_shares":32559100},
 "1302094":{"company":"G-Sumasapo","event":"correction_disclosure","correction":True}
}
checked=0
for doc_id, expected in goldens.items():
    text_path=ROOT/(doc_id+".txt")
    assert text_path.exists(), f"Missing source text for TDnet document {doc_id}"
    text=text_path.read_text(encoding="utf-8")
    parsed=parse(text)
    event=extract_event("",text)
    # Use original title from the fetched result record to retain the document event type.
    import json
    rows=json.loads((ROOT/"holdout_results.json").read_text(encoding="utf-8"))
    row=next(x for x in rows if str(x["id"])==doc_id)
    title=row["title"]
    event=extract_event(title,text)
    classification=classify(title,text)
    if expected.get("correction"):
        assert classification["event_type"]=="correction_disclosure",(doc_id,classification)
        assert event["actual_shares"] is None and event["actual_amount_yen"] is None,(doc_id,event)
    if expected.get("event"):
        assert event["event_type"]==expected["event"],(doc_id,event)
    for key,value in expected.items():
        if key in ("company","event","correction"): continue
        if key in ("actual_shares","actual_amount","planned_shares","planned_amount"):
            field={"actual_shares":"actual_shares","actual_amount":"actual_amount_yen",
                   "planned_shares":"planned_shares","planned_amount":"planned_amount_yen"}[key]
            got=event[field]
            assert got is not None and got["value"]==value,(doc_id,key,value,got)
        else:
            got=parsed.get(key)
            assert got is not None and got["value"]==value,(doc_id,key,value,got)
    # Actual and planned values must never coexist for announcement-only ToSTNeT.
    if expected.get("event")=="tostnet_announcement":
        assert event["execution_status"]=="planned_only" and event["actual_shares"] is None and event["actual_amount_yen"] is None,(doc_id,event)
    checked+=1
assert checked==10, f"Expected 10 independently reviewed source PDFs, got {checked}"
print("PASS: 10 source-PDF golden audits across ordinary, interim, ToSTNeT, tender-offer and correction disclosures")
