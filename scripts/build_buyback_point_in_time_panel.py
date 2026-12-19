"""Lossless point-in-time panels from the already-screened TDnet candidate universe.

Every input candidate ID is retained. Full-history issuer statistics are descriptive
only and must not select historical investable issuers. Month-end snapshots contain
only events published by that month end. Titles are screening labels, never numeric
buyback facts.
"""
import argparse,calendar,csv,pathlib,re
from collections import defaultdict,Counter
EVENT_TYPES=("resolution_candidate","monthly_status_candidate","tostnet_announcement","tostnet_result","correction","cancellation","treasury_share_disposal","preferred_share_redemption","tender_offer_announcement","tender_offer_result","tender_offer_or_application","other_buyback_related_review","other_self_share_related")
def normalize_code(value):
 c=str(value or "").strip()
 return c[:4] if len(c)==5 and c.endswith("0") and c[:4].isdigit() else c
def month_range(start_ym,end_ym):
 y,m=map(int,start_ym.split("-"));ey,em=map(int,end_ym.split("-"))
 while (y,m)<=(ey,em):
  yield f"{y:04d}-{m:02d}"
  m+=1
  if m==13:y+=1;m=1
def classify_title(title):
 t=title or ""
 if "訂正" in t:return "correction"
 if re.search(r"[A-ZＥＦＧＨＩＪＫＬＭＮＯＰＱＲＳＴＵＶＷＸＹＺ]種優先株式",t) and ("取得条項" in t or "金銭対価" in t):return "preferred_share_redemption"
 if any(x in t for x in ("社員持株会","譲渡制限付株式","株式報酬","第三者割当による自己株式の処分")):return "treasury_share_disposal"
 if "ToSTNeT" in t or "ＴｏＳＴＮｅＴ" in t:return "tostnet_result" if "結果" in t else "tostnet_announcement"
 if "公開買付" in t and "結果" in t:return "tender_offer_result"
 if "公開買付" in t and "自己株式の取得" in t and "及び" in t:return "resolution_candidate"
 if "公開買付" in t:return "tender_offer_announcement"
 if any(x in t for x in ("取得に係る事項の決定","取得にかかる事項の決定","取得に関する事項の決定","自己株取得に係る事項の決定","取得枠")) and any(x in t for x in ("取得","買付")):return "resolution_candidate"
 if any(x in t for x in ("市場買付","市場買い付け","取得状況","買付状況","取得結果","取得終了","取得完了","取得状況（途中経過）")):return "monthly_status_candidate"
 if "消却" in t:return "cancellation"
 if "取得" in t or "買付" in t:return "other_buyback_related_review"
 return "other_self_share_related"
def build_panels(input_csv,cohort_csv,event_csv,monthly_csv,min_status=2,dense_monthly_csv=None,cutoff_month='2026-11'):
 issuers=defaultdict(lambda:{"names":Counter(),"rows":[],"first":"","last":""})
 events=[];ids=Counter()
 with pathlib.Path(input_csv).open(encoding="utf-8-sig",newline="") as f:
  for row in csv.DictReader(f):
   did=str(row.get("id","")).strip();published=str(row.get("publication_datetime","")).strip()
   source_code=str(row.get("company_code","")).strip()
   code=normalize_code(source_code)
   market_code=(source_code if len(source_code)==5 and source_code.endswith("0") and source_code[:4].isdigit()
                else code+"0" if len(code)==4 and code.isdigit() else source_code)
   if not did or not published or not code or not source_code:raise ValueError(f"Candidate row missing id/publication_datetime/company_code: {row}")
   title=row.get("title","")
   # The input is the authoritative, already-screened candidate universe.
   # Never re-filter candidate IDs by title here: upstream rules and manual
   # overrides are the source of membership; title classification is metadata.
   et=classify_title(title)
   rec={"disclosure_id":did,"publication_datetime":published,"availability_timestamp":published,"availability_timestamp_source":"Yanoshin third-party TDnet index","availability_timestamp_verification_status":"not_independently_verified_against_official_TDnet_history","event_date":published[:10],"event_month":published[:7],"company_code":code,"source_company_code":source_code,"market_data_code":market_code,"company_name":row.get("company_name",""),"title":row.get("title",""),"event_type":et,"document_url":row.get("document_url",""),"source_asof_rule":"Proxy usable only at/after third-party index publication_datetime; official timestamp verification remains required","classification_status":"title_metadata_screen_only_not_pdf_verified"}
   events.append(rec);ids[did]+=1;g=issuers[code];g["names"][rec["company_name"]]+=1;g["rows"].append(rec)
   if not g["first"] or published<g["first"]:g["first"]=published
   if not g["last"] or published>g["last"]:g["last"]=published
 events.sort(key=lambda x:(x["company_code"],x["publication_datetime"],x["disclosure_id"]))
 for x in events:x["duplicate_disclosure_id"]=ids[x["disclosure_id"]]>1
 # Descriptive cohort includes every issuer in the candidate input; never use full-history
 # counts as a historical eligibility rule.
 cohort=[]
 for code,g in sorted(issuers.items()):
  ordered=sorted(g["rows"],key=lambda x:(x["publication_datetime"],x["disclosure_id"]))
  cnt=Counter(x["event_type"] for x in ordered)
  aliases=sorted({x["company_name"] for x in ordered if x["company_name"]})
  first_named=next((x for x in ordered if x["company_name"]),ordered[0] if ordered else {})
  cohort.append({"company_code":code,"source_company_codes":";".join(sorted({x["source_company_code"] for x in ordered})),"market_data_codes":";".join(sorted({x["market_data_code"] for x in ordered})),"company_name":first_named.get("company_name",""),"first_observed_company_name":first_named.get("company_name",""),"first_observed_company_name_at":first_named.get("publication_datetime",""),"observed_company_name_variants":";".join(aliases),"disclosure_count_full_history":len(ordered),"resolution_count_full_history":cnt["resolution_candidate"],"monthly_status_count_full_history":cnt["monthly_status_candidate"],"tostnet_count_full_history":cnt["tostnet_announcement"]+cnt["tostnet_result"],"first_date":g["first"],"last_date":g["last"],"cohort_rule":"all_issuers_in_candidate_input_no_future_based_selection","cohort_usage":"descriptive_only_not_for_historical_backtest_selection","classification_status":"title_metadata_screen_only_not_pdf_verified"})
 # Issuer-month snapshots become available at month-end and only accumulate prior published events.
 month_counts=defaultdict(Counter);month_names=defaultdict(list);month_source_codes=defaultdict(set);month_market_codes=defaultdict(set)
 for x in events:
  key=(x["company_code"],x["event_month"])
  month_counts[key][x["event_type"]]+=1;month_names[key].append(x)
  month_source_codes[key].add(x["source_company_code"]);month_market_codes[key].add(x["market_data_code"])
 monthly=[];running=defaultdict(Counter);current_names={};current_name_asof={}
 for code,month in sorted(month_counts):
  running[code].update(month_counts[(code,month)]);year,mon=map(int,month.split("-"));last=calendar.monthrange(year,mon)[1]
  key=(code,month)
  # Use the last name value disclosed by this issuer in this month; carry it
  # forward only after that publication timestamp. Never use a future modal name.
  name_rows=month_names[key]
  named_rows=[x for x in name_rows if x["company_name"]]
  if named_rows:
   latest_name_row=named_rows[-1]
   current_names[code]=latest_name_row["company_name"]
   current_name_asof[code]=latest_name_row["publication_datetime"]
  rec={"company_code":code,"source_company_codes":";".join(sorted(month_source_codes[key])),"market_data_codes":";".join(sorted(month_market_codes[key])),"company_name":current_names.get(code,""),"company_name_asof_timestamp":current_name_asof.get(code,""),"event_month":month,"availability_timestamp":f"{year:04d}-{mon:02d}-{last:02d} 23:59:59","availability_timestamp_source":"derived month-end from third-party index publication_datetime","availability_timestamp_verification_status":"not_independently_verified_against_official_TDnet_history","snapshot_rule":"counts_only_disclosures_published_on_or_before_month_end; company_name_asof_last_disclosed_name"}
  for et in EVENT_TYPES:rec[et+"_monthly"]=month_counts[(code,month)][et];rec[et+"_cumulative"]=running[code][et]
  monthly.append(rec)
 # Dense monthly panel: one row per issuer-month from first observed candidate
 # through the last fully completed month. Zero-event months are explicit zeros,
 # and the current partial month is excluded by the caller's cutoff_month.
 dense_monthly=[]
 cutoff_year,cutoff_mon=map(int,cutoff_month.split("-"))
 cutoff_end=f"{cutoff_year:04d}-{cutoff_mon:02d}-{calendar.monthrange(cutoff_year,cutoff_mon)[1]:02d} 23:59:59"
 dense_by_code=defaultdict(list)
 for x in events:
  if x["publication_datetime"]<=cutoff_end:
   dense_by_code[x["company_code"]].append(x)
 for code,rows in sorted(dense_by_code.items()):
  rows.sort(key=lambda x:(x["publication_datetime"],x["disclosure_id"]))
  first_month=min(x["event_month"] for x in rows)
  month_events=defaultdict(list)
  for x in rows:month_events[x["event_month"]].append(x)
  running=Counter();current_name="";current_name_asof="";source_codes=set();market_codes=set()
  for ym in month_range(first_month,cutoff_month):
   year,mon=map(int,ym.split("-"))
   for x in month_events.get(ym,[]):
    running[x["event_type"]]+=1
    if x["company_name"]:
     current_name=x["company_name"];current_name_asof=x["publication_datetime"]
    source_codes.add(x["source_company_code"]);market_codes.add(x["market_data_code"])
   last=calendar.monthrange(year,mon)[1]
   month_end_at=f"{year:04d}-{mon:02d}-{last:02d} 23:59:59"
   rec={
    "company_code":code,
    "source_company_codes":";".join(sorted(source_codes)),
    "market_data_codes":";".join(sorted(market_codes)),
    "company_name":current_name,
    "company_name_asof_timestamp":current_name_asof,
    "snapshot_month":ym,
    "available_at":month_end_at,
    "snapshot_cutoff_month":cutoff_month,
    "month_complete":"true",
    "has_candidate_disclosure_month":str(bool(month_events.get(ym))).lower(),
    "candidate_event_count_month":len(month_events.get(ym,[])),
    "candidate_event_count_cumulative":sum(running.values()),
    "availability_timestamp_source":"derived month-end from third-party index publication_datetime",
    "availability_timestamp_verification_status":"not_independently_verified_against_official_TDnet_history",
    "snapshot_rule":"dense issuer-month panel; zero-event months explicitly retained; events published through month-end only"
   }
   for et in EVENT_TYPES:
    rec[et+"_monthly"]=sum(1 for x in month_events.get(ym,[]) if x["event_type"]==et)
    rec[et+"_cumulative"]=running[et]
   dense_monthly.append(rec)
 def write(path,rows):
  path=pathlib.Path(path);path.parent.mkdir(parents=True,exist_ok=True);fields=list(rows[0]) if rows else []
  with path.open("w",encoding="utf-8-sig",newline="") as f:
   w=csv.DictWriter(f,fieldnames=fields)
   if fields:w.writeheader();w.writerows(rows)
 write(cohort_csv,cohort);write(event_csv,events);write(monthly_csv,monthly)
 if dense_monthly_csv:
  write(dense_monthly_csv,dense_monthly)
 return {"candidate_issuers":len(cohort),"event_rows":len(events),"issuer_month_rows":len(monthly),"dense_issuer_month_rows":len(dense_monthly),"dense_monthly_cutoff":cutoff_month if dense_monthly_csv else None,"candidate_universe_rows_in":len(events),"unique_disclosure_ids":len(ids),"duplicate_disclosure_ids":sum(ids[x["disclosure_id"]]>1 for x in events),"input_rows_preserved":len(events),"precision_recall_status":"not_estimated_title_metadata_only","actual_execution_amounts_inferred":0,"cohort_is_descriptive_only":True}
if __name__=="__main__":
 p=argparse.ArgumentParser();p.add_argument("--input",required=True);p.add_argument("--cohort",required=True);p.add_argument("--events",required=True);p.add_argument("--monthly",required=True);p.add_argument("--monthly-dense",default=None,help="Optional balanced issuer-month panel with explicit zero-event months");p.add_argument("--cutoff-month",default="2026-11",help="Last fully completed month for the dense monthly panel");p.add_argument("--min-status",type=int,default=2,help="Deprecated compatibility argument");a=p.parse_args()
 import json
 print(json.dumps(build_panels(a.input,a.cohort,a.events,a.monthly,a.min_status,a.monthly_dense,a.cutoff_month),ensure_ascii=False))
