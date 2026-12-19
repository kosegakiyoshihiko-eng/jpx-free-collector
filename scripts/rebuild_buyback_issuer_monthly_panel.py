import argparse,json
from pathlib import Path
import pandas as pd
T=["cancellation","correction","monthly_status_candidate","other_buyback_related_review","other_self_share_related","resolution_candidate","tender_offer_or_application","tostnet_announcement","tostnet_result","treasury_share_disposal"]
R=["disclosure_id","company_code","company_name","publication_datetime","event_type"]
def rebuild(src,out,aliases,cutoff="2026-11-30 23:59:59"):
 d=pd.read_csv(src,dtype=str).fillna("")
 miss=[x for x in R if x not in d]
 if miss: raise ValueError("Missing columns: "+str(miss))
 if d.disclosure_id.duplicated().any(): raise ValueError("Duplicate disclosure IDs; source reconciliation required")
 d["dt"]=pd.to_datetime(d.publication_datetime,errors="coerce")
 if d.dt.isna().any(): raise ValueError("Unparseable timestamp")
 d=d[d.dt<=pd.Timestamp(cutoff)].copy()
 if d.company_code.eq("").any(): raise ValueError("Missing issuer code")
 unknown=sorted(set(d.event_type)-set(T))
 if unknown: raise ValueError("Unknown event types: "+str(unknown))
 d["event_month"]=d.dt.dt.strftime("%Y-%m")
 alias=[]
 for code,g in d.groupby("company_code",sort=True):
  ns=sorted(set(g.company_name))
  alias.append({"company_code":code,"company_name_aliases":"; ".join(ns),"alias_count":len(ns),"first_seen":g.dt.min(),"last_seen":g.dt.max()})
 rows=[]
 for code,g in d.groupby("company_code",sort=True):
  gm=g.groupby(["event_month","event_type"]).size().unstack(fill_value=0)
  for t in T:
   if t not in gm: gm[t]=0
  gm=gm[T].sort_index(); cu=gm.cumsum()
  for m in gm.index:
   mg=g[g.event_month==m].sort_values(["dt","disclosure_id"])
   r={"company_code":code,"company_name":mg.iloc[-1].company_name,"company_name_variants_in_month":"; ".join(sorted(set(mg.company_name))),"event_month":m}
   for t in T: r[t]=int(gm.loc[m,t]);r["cumulative_"+t]=int(cu.loc[m,t])
   r.update({"information_cutoff":"month_end","available_at":pd.Period(m,freq="M").end_time.strftime("%Y-%m-%d 23:59:59 JST"),"partial_month":False,"data_scope":"event_id_aggregated_title_candidates_not_actual_amounts","source_event_count":len(mg)})
   rows.append(r)
 o=pd.DataFrame(rows).sort_values(["company_code","event_month"])
 if o.duplicated(["company_code","event_month"]).any(): raise AssertionError("nonunique issuer-month key")
 Path(out).parent.mkdir(parents=True,exist_ok=True);Path(aliases).parent.mkdir(parents=True,exist_ok=True)
 o.to_csv(out,index=False,encoding="utf-8-sig")
 pd.DataFrame(alias).to_csv(aliases,index=False,encoding="utf-8-sig")
 return {"events":len(d),"unique_disclosure_ids":d.disclosure_id.nunique(),"issuers":d.company_code.nunique(),"issuer_month_rows":len(o),"duplicate_keys":int(o.duplicated(["company_code","event_month"]).sum()),"issuers_with_multiple_names":sum(x["alias_count"]>1 for x in alias),"events_represented":int(o.source_event_count.sum())}
def main():
 p=argparse.ArgumentParser();p.add_argument("--input",required=True);p.add_argument("--output",required=True);p.add_argument("--aliases",required=True);p.add_argument("--cutoff",default="2026-11-30 23:59:59");a=p.parse_args()
 print(json.dumps(rebuild(a.input,a.output,a.aliases,a.cutoff),ensure_ascii=False,indent=2))
if __name__=="__main__":main()
