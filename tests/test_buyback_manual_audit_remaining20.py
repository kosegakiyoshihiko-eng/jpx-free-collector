import pathlib, sys, json, re
sys.path.insert(0,"scripts")
from extract_buyback_events import extract_event
from parse_buyback_fields import parse
from classify_buyback_disclosures import classify
from ocr_buyback_pdf import parse_cyberagent_ocr

ROOT=pathlib.Path("buyback_holdout")
rows=json.loads((ROOT/"holdout_results.json").read_text(encoding="utf-8"))
def source(doc_id):
    return (ROOT/(doc_id+".txt")).read_text(encoding="utf-8")
def title(doc_id):
    return next(r["title"] for r in rows if str(r["id"])==doc_id)
def check_event(doc_id,kind,shares=None,amount=None,status="actual_result_reported"):
    txt=source(doc_id); e=extract_event(title(doc_id),txt)
    assert e["event_type"]==kind,(doc_id,e)
    assert e["execution_status"]==status,(doc_id,e)
    if shares is not None: assert e["actual_shares"] and e["actual_shares"]["value"]==shares,(doc_id,e)
    if amount is not None: assert e["actual_amount_yen"] and e["actual_amount_yen"]["value"]==amount,(doc_id,e)
    if status=="planned_only":
        assert e["actual_shares"] is None and e["actual_amount_yen"] is None,(doc_id,e)
    return e

# 19 issuer-side disclosures and one exclusion; values manually transcribed from original PDF text.
check_event("1302073","ordinary_market_buyback",223300,110758300)
check_event("1302007","tostnet_announcement",status="planned_only")
e=extract_event(title("1302007"),source("1302007"))
assert e["planned_shares"] and e["planned_shares"]["value"]==110000,e
assert e["planned_amount_yen"] and e["planned_amount_yen"]["value"]==201520000,e
check_event("1301834","ordinary_market_buyback",88600,49954500)
check_event("1301829","tostnet_result",340000,581740000)
check_event("1301830","tostnet_result",2698200,3003096600)
check_event("1301631","ordinary_market_buyback",45800,71436700)
check_event("1301633","ordinary_market_buyback",197200,54886900)
p=parse(source("1301633"))
assert p["cumulative_amount"] and p["cumulative_amount"]["value"]==99979800,(p["cumulative_amount"],source("1301633"))
check_event("1301643","ordinary_market_buyback",145400,205476000)
# This notice has two distinct periods: monthly activity and full-period acquisition result.
# Do not pair monthly shares with cumulative amount.
txt=source("1301648")
m=re.search(r"１．自己株式の取得状況.*?（2）取得した株式の総数\s*103,200 株.*?（3）取得価額の総額\s*109,075,000 円",txt,re.S)
assert m, "Keiwa monthly actual shares/amount section mismatch"
m2=re.search(r"２．自己株式の取得結果.*?（2）取得した株式の総数\s*650,000 株.*?（3）株式の取得価額の総額\s*741,759,400 円",txt,re.S)
assert m2, "Keiwa full-period result section mismatch"
e=extract_event(title("1301648"),txt)
assert e["actual_shares"] and e["actual_shares"]["value"]==103200,e
assert e["actual_amount_yen"] and e["actual_amount_yen"]["value"]==109075000,e
assert e["total_shares"] and e["total_shares"]["value"]==650000,e
assert e["total_amount_yen"] and e["total_amount_yen"]["value"]==741759400,e
check_event("1301656","ordinary_market_buyback",4357800,5632970450)
ocr=json.loads((ROOT/"1301656.ocr.json").read_text(encoding="utf-8"))
ocr_fields=parse_cyberagent_ocr(ocr["text"])
assert ocr_fields["period_shares"]["value"]==4357800,ocr_fields
assert ocr_fields["period_amount_yen"]["value"]==5632970450,ocr_fields
assert ocr_fields["cumulative_shares"]["value"]==9109600,ocr_fields
assert ocr_fields["cumulative_amount_yen"]["value"]==11999975100,ocr_fields
check_event("1301664","ordinary_market_buyback",1664800,4939470600)
check_event("1301665","ordinary_market_buyback",7300,15859100)
check_event("1301673","issuer_tender_offer_result",646928,1111422304)
check_event("1301590","tostnet_result",1050000,2880150000)
check_event("1301502","ordinary_market_buyback",106100,120837900)
# TOPPAN sold its holding into artience's issuer tender offer; exclude from issuer buyback purchases.
e=extract_event(title("1301313"),source("1301313"))
assert e["execution_status"]=="not_issuer_buyback" and e["actual_shares"] is None,e
assert classify(title("1301313"),source("1301313"))["event_type"]=="shareholder_tender_offer_application"
check_event("1301314","ordinary_market_buyback",3225000,6494517150)
check_event("1301234","ordinary_market_buyback",932500,3059031998)
check_event("1301017","ordinary_market_buyback",185300,136318900)
check_event("1300502","ordinary_market_buyback",997600,1372885600)
print("PASS: remaining 20-source audit; 19 issuer-side events + one shareholder-sale exclusion")
