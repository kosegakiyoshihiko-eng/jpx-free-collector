"""Lossless point-in-time panels from the already-screened TDnet candidate universe.

Every input candidate ID is retained. Full-history issuer statistics are descriptive
only and must not select historical investable issuers. Month-end snapshots contain
only events published by that month end. Titles are screening labels, never numeric
buyback facts.
"""
import argparse,calendar,csv,pathlib,re
from collections import defaultdict,Counter
CANDIDATE_KEYWORDS=(
 "自己株式の取得","自己株式取得","自社株買い","自己株式立会外買付",
 "ToSTNeT-3","ToSTNeT－3","自己株式の公開買付け","自己株式の取得状況",
 "自己株式の市場買付","立会市場における取引による自己株式の買付け",
 "自己株式の買付状況","自己株式の買付けに関する",
 "自己株式（普通株式）の取得状況","自己株式（普通株式）取得",
 "自己株式の市場買い付け","自己株式に取得状況","自己株式 の取得状況",
 "自己株式の立会外買付取引","自己株取得に係る事項",
 "自己株式の消却および取得枠設定","自己株式に係る取得"
)
EVENT_TYPES=("resolution_candidate","monthly_status_candidate","tostnet_announcement","tostnet_result","correction","cancellation","treasury_share_disposal","preferred_share_redemption","tender_offer_or_application","other_buyback_related_review","other_self_share_related")
def normalize_code(value):
 c=str(value or "").strip()
 return c[:4] if len(c)==5 and c.endswith("0") and c[:4].isdigit() else c
def classify_title(title):
 t=title or ""
 if "訂正" in t:return "correction"
 if re.search(r"[A-ZＥＦＧＨＩＪＫＬＭＮＯＰＱＲＳＴＵＶＷＸＹＺ]種優先株式",t) and ("取得条項" in t or "金銭対価" in t):return "preferred_share_redemption"
 if any(x in t for x in ("社員持株会","譲渡制限付株式","株式報酬","第三者割当による自己株式の処分")):return "treasury_share_disposal"
 if "ToSTNeT" in t or "ＴｏＳＴＮｅＴ" in t:return "tostnet_result" if "結果" in t else "tostnet_announcement"
 if "公開買付" in t:return "tender_offer_or_application"
 if any(x in t for x in ("取得に係る事項の決定","取得に関する事項の決定","自己株取得に係る事項の決定","取得枠")) and any(x in t for x in ("取得","買付")):return "resolution_candidate"
 if any(x in t for x in ("市場買付","市場買い付け","取得状況","買付状況","取得結果","取得終了","取得完了","取得状況（途中経過）")):return "monthly_status_candidate"
 if "消却" in t:return "cancellation"
 if "取得" in t or "買付" in t:return "other_buyback_related_review"
 return "other_self_share_related"
def build_panels(input_csv,cohort_csv,event_csv,monthly_csv,min_status=2):
 issuers=defaultdict(lambda:{"names":Counter(),"rows":[],"first":"","last":""})
 events=[];ids=Counter()
 with pathlib.Path(input_csv).open(encoding="utf-8-sig",newline="") as f:
  for row in csv.DictReader(f):
   did=str(row.get("id","")).strip();published=str(row.get("publication_datetime","")).strip();code=normalize_code(row.get("company_code",""))
   if not did or not published or not code:raise ValueError(f"Candidate row missing id/publication_datetime/company_code: {row}")
   title=row.get("title","")
   # Input may be the full disclosure universe. Use the same broad candidate
   # keyword set as the upstream collector, including "自己株取得" variants.
   if "自己株式" not in title and "自社株" not in title and not any(k.lower() in title.lower() for k in CANDIDATE_KEYWORDS):
    continue
   et=classify_title(title)
   rec={"disclosure_id":did,"publication_datetime":published,"availability_timestamp":published,"event_date":published[:10],"event_month":published[:7],"company_code":code,"company_name":row.get("company_name",""),"title":row.get("title",""),"event_type":et,"document_url":row.get("document_url",""),"source_asof_rule":"Usable only at/after publication_datetime","classification_status":"title_metadata_screen_only_not_pdf_verified"}
   events.append(rec);ids[did]+=1;g=issuers[code];g["names"][rec["company_name"]]+=1;g["rows"].append(rec)
   if not g["first"] or published<g["first"]:g["first"]=published
   if not g["last"] or published>g["last"]:g["last"]=published
 events.sort(key=lambda x:(x["company_code"],x["publication_datetime"],x["disclosure_id"]))
 for x in events:x["duplicate_disclosure_id"]=ids[x["disclosure_id"]]>1
 # Descriptive cohort includes every issuer in the candidate input; never use full-history
 # counts as a historical eligibility rule.
 cohort=[]
 for code,g in sorted(issuers.items()):
  cnt=Counter(x["event_type"] for x in g["rows"])
  cohort.append({"company_code":code,"company_name":g["names"].most_common(1)[0][0],"disclosure_count_full_history":len(g["rows"]),"resolution_count_full_history":cnt["resolution_candidate"],"monthly_status_count_full_history":cnt["monthly_status_candidate"],"tostnet_count_full_history":cnt["tostnet_announcement"]+cnt["tostnet_result"],"first_date":g["first"],"last_date":g["last"],"cohort_rule":"all_issuers_in_candidate_input_no_future_based_selection","cohort_usage":"descriptive_only_not_for_historical_backtest_selection","classification_status":"title_metadata_screen_only_not_pdf_verified"})
 # Issuer-month snapshots become available at month-end and only accumulate prior published events.
 month_counts=defaultdict(Counter);names={}
 for x in events:month_counts[(x["company_code"],x["event_month"])][x["event_type"]]+=1;names[x["company_code"]]=x["company_name"]
 monthly=[];running=defaultdict(Counter)
 for code,month in sorted(month_counts):
  running[code].update(month_counts[(code,month)]);year,mon=map(int,month.split("-"));last=calendar.monthrange(year,mon)[1]
  rec={"company_code":code,"company_name":names[code],"event_month":month,"availability_timestamp":f"{year:04d}-{mon:02d}-{last:02d} 23:59:59","snapshot_rule":"counts_only_disclosures_published_on_or_before_month_end"}
  for et in EVENT_TYPES:rec[et+"_monthly"]=month_counts[(code,month)][et];rec[et+"_cumulative"]=running[code][et]
  monthly.append(rec)
 def write(path,rows):
  path=pathlib.Path(path);path.parent.mkdir(parents=True,exist_ok=True);fields=list(rows[0]) if rows else []
  with path.open("w",encoding="utf-8-sig",newline="") as f:
   w=csv.DictWriter(f,fieldnames=fields)
   if fields:w.writeheader();w.writerows(rows)
 write(cohort_csv,cohort);write(event_csv,events);write(monthly_csv,monthly)
 return {"candidate_issuers":len(cohort),"event_rows":len(events),"issuer_month_rows":len(monthly),"unique_disclosure_ids":len(ids),"duplicate_disclosure_ids":sum(ids[x["disclosure_id"]]>1 for x in events),"input_rows_preserved":len(events),"precision_recall_status":"not_estimated_title_screen_only","actual_execution_amounts_inferred":0,"cohort_is_descriptive_only":True}
if __name__=="__main__":
 p=argparse.ArgumentParser();p.add_argument("--input",required=True);p.add_argument("--cohort",required=True);p.add_argument("--events",required=True);p.add_argument("--monthly",required=True);p.add_argument("--min-status",type=int,default=2,help="Deprecated compatibility argument");a=p.parse_args()
 import json
 print(json.dumps(build_panels(a.input,a.cohort,a.events,a.monthly,a.min_status),ensure_ascii=False))
