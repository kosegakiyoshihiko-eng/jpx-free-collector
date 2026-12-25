import importlib.util, tempfile
from pathlib import Path
import pandas as pd
spec=importlib.util.spec_from_file_location("panel_audit","scripts/audit_buyback_monthly_panel.py")
mod=importlib.util.module_from_spec(spec); spec.loader.exec_module(mod)
with tempfile.TemporaryDirectory() as td:
 p=Path(td)/"panel.csv"
 rows=[]
 for code,name,month,n in [("13010","極洋","2022-04",1),("13010","キョクヨー","2022-04",2),("13760","カネコ種苗","2022-05",1)]:
  rows.append({"company_code":code,"company_name":name,"event_month":month,"cancellation":0,"correction":0,"monthly_status_candidate":n,"other_buyback_related_review":0,"other_self_share_related":0,"resolution_candidate":0,"tender_offer_or_application":0,"tostnet_announcement":0,"tostnet_result":0,"treasury_share_disposal":0,"information_cutoff":"month_end","available_at":"2022-04-30 23:59:59 JST","partial_month":False,"data_scope":"disclosure_counts_only_not_buyback_amounts"})
 pd.DataFrame(rows).to_csv(p,index=False)
 r=mod.audit(p)
 assert r["rows"]==3 and r["unique_company_codes"]==2
 assert r["duplicate_company_month_rows_beyond_first"]==1
 assert r["duplicate_company_month_groups"]==1
 assert r["company_codes_not_5_char_alnum"]==0 and r["company_codes_not_ending_in_zero"]==0
print("PASS: detects duplicate company-month keys and preserves 5-character issuer codes")
