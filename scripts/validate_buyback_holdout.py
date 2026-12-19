import argparse

# This script downloads source PDFs from TDnet. It must fail closed unless
# written JPXI permission or a valid license has been obtained and referenced.
_auth_parser = argparse.ArgumentParser()
_auth_parser.add_argument("--authorization-confirmed", action="store_true")
_auth_parser.add_argument("--authorization-reference", default="")
_auth_args = _auth_parser.parse_args()
if not _auth_args.authorization_confirmed or not _auth_args.authorization_reference.strip():
    raise SystemExit(
        "BLOCKED: TDnet holdout PDF retrieval requires written JPXI permission "
        "or a valid license reference."
    )

import json, pathlib, urllib.request, urllib.parse, time, hashlib, csv
import pymupdf, sys
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from parse_buyback_fields import parse
from classify_buyback_disclosures import classify
from extract_buyback_events import extract_event
from ocr_buyback_pdf import ocr_pdf, parse_cyberagent_ocr

OUT=pathlib.Path('buyback_holdout'); OUT.mkdir(exist_ok=True)
BASE='https://webapi.yanoshin.jp/webapi/tdnet/list'
DATES=['20261218','20261217','20261216','20261215','20261214','20261211','20261210','20261209','20261208','20261207','20261204','20261203','20261202','20261201','20261130','20261127','20261126','20261125','20261124','20261120','20261119','20261118','20261117','20261116','20261113','20261112','20261111','20261110','20261109','20261106']
KEYWORDS=[
 '自己株式の取得状況','自己株式の取得結果','自己株式の取得終了',
 '自己株式の取得に関するお知らせ','自己株式立会外買付取引',
 '自己株式の公開買付け','自己株式の市場買付','自己株式の市場買付け',
 '自己株式の市場買い付け','立会市場における取引による自己株式の買付け',
 '自己株式の買付状況','自己株式（普通株式）の取得状況'
]
def get_json(day):
 url=f'{BASE}/{day}.json?'+urllib.parse.urlencode({'limit':'1500'})
 req=urllib.request.Request(url,headers={'User-Agent':'IRCS-IR-Research/1.0','Accept':'application/json'})
 with urllib.request.urlopen(req,timeout=45) as r:return json.loads(r.read().decode('utf-8'))
def fetch_pdf(url,dest):
 candidates=[url]
 if 'rd.php?' in url:candidates.append(url.split('rd.php?',1)[1])
 errors=[]
 for u in dict.fromkeys(candidates):
  try:
   req=urllib.request.Request(u,headers={'User-Agent':'Mozilla/5.0','Accept':'application/pdf,*/*'})
   with urllib.request.urlopen(req,timeout=45) as r:raw=r.read()
   if not raw.startswith(b'%PDF'):raise RuntimeError('not PDF')
   dest.write_bytes(raw);return raw
  except Exception as e:errors.append(str(e))
 raise RuntimeError(';'.join(errors))
seen=set();rows=[];failures=[]
for day in DATES:
 try:payload=get_json(day)
 except Exception as e:
  failures.append({'date':day,'error':'API '+str(e)[:250]});continue
 for wrapper in payload.get('items',[]):
  x=wrapper.get('Tdnet',wrapper);title=str(x.get('title') or '')
  if not any(k in title for k in KEYWORDS):continue
  code=str(x.get('company_code') or x.get('code') or '');docid=str(x.get('id') or '')
  url=str(x.get('document_url') or x.get('url') or '')
  if not code or not docid or not url or code in seen:continue
  seen.add(code)
  try:
   dest=OUT/(docid+'.pdf');raw=fetch_pdf(url,dest);doc=pymupdf.open(dest);txt='\n'.join(pg.get_text('text') for pg in doc)
   ocr_meta=None
   if len(txt.strip()) < 30:
    ocr_meta=ocr_pdf(dest)
    txt=ocr_meta["text"]
    (OUT/(docid+'.ocr.json')).write_text(json.dumps(ocr_meta,ensure_ascii=False,indent=2),encoding='utf-8')
   (OUT/(docid+'.txt')).write_text(txt,encoding='utf-8');parsed=parse(txt)
   event=classify(title,txt)
   event_extract=extract_event(title,txt)
   if ocr_meta is not None and code.startswith("4751"):
    op=parse_cyberagent_ocr(txt)
    parsed.update({
     "period_shares":op["period_shares"],
     "period_amount":op["period_amount_yen"],
     "resolution_limit_shares":op["resolution_limit_shares"],
     "resolution_limit_amount":op["resolution_limit_amount_yen"],
     "cumulative_shares":op["cumulative_shares"],
     "cumulative_amount":op["cumulative_amount_yen"]
    })
   rows.append({'id':docid,'date':day,'company_code':code,'company_name':x.get('company_name') or x.get('company'),'title':title,'pages':len(doc),'pdf_sha256':hashlib.sha256(raw).hexdigest(),'text_chars':len(txt),'ocr_used':ocr_meta is not None,'ocr_engine':ocr_meta['engine'] if ocr_meta else None,'event_type':event['event_type'],'actual_execution_evidence':event['actual_execution_evidence'],'classification_reason':event['reason'],'event_extraction':event_extract,'parsed':parsed})
  except Exception as e:failures.append({'date':day,'id':docid,'code':code,'title':title,'error':str(e)[:300]})
  if len(rows)>=50:break
  time.sleep(.4)
 if len(rows)>=50:break
 time.sleep(.8)
(OUT/'holdout_results.json').write_text(json.dumps(rows,ensure_ascii=False,indent=2),encoding='utf-8')
(OUT/'holdout_failures.json').write_text(json.dumps(failures,ensure_ascii=False,indent=2),encoding='utf-8')
fields=['id','date','company_code','company_name','title','pages','text_chars','event_type','actual_execution_evidence','event_execution_status','event_actual_shares','event_actual_amount_yen','event_planned_shares','event_planned_amount_yen','event_review_required','ocr_used','ocr_engine','period_shares','period_amount','cumulative_shares','cumulative_amount','resolution_limit_shares','resolution_limit_amount']
with (OUT/'holdout_results.csv').open('w',newline='',encoding='utf-8-sig') as f:
 w=csv.DictWriter(f,fieldnames=fields);w.writeheader()
 for r in rows:
  row={k:r.get(k,'') for k in fields}
  ex=r["event_extraction"]
  row["event_execution_status"]=ex["execution_status"]
  row["event_actual_shares"]=ex["actual_shares"]["value"] if ex["actual_shares"] else ""
  row["event_actual_amount_yen"]=ex["actual_amount_yen"]["value"] if ex["actual_amount_yen"] else ""
  row["event_planned_shares"]=ex["planned_shares"]["value"] if ex["planned_shares"] else ""
  row["event_planned_amount_yen"]=ex["planned_amount_yen"]["value"] if ex["planned_amount_yen"] else ""
  row["event_review_required"]=ex["review_required"]
  for k in fields[17:]:
   v=r['parsed'].get(k);row[k]=v['value'] if v else ''
  w.writerow(row)
field_keys=["period_shares","period_amount","cumulative_shares","cumulative_amount","resolution_limit_shares","resolution_limit_amount"]
nonempty_text=sum(1 for r in rows if r["text_chars"]>0)
field_counts={k:sum(1 for r in rows if r["parsed"].get(k) is not None) for k in field_keys}
title_groups={
 "tostnet_announcement":sum(1 for r in rows if "ToSTNeT-3" in r["title"] and "結果" not in r["title"]),
 "tostnet_result":sum(1 for r in rows if "ToSTNeT-3" in r["title"] and "結果" in r["title"]),
 "tender_offer":sum(1 for r in rows if "公開買付け" in r["title"]),
 "ordinary_buyback":sum(1 for r in rows if "ToSTNeT-3" not in r["title"] and "公開買付け" not in r["title"])
}
summary={"status":"FETCH_PASS_PARSER_UNVALIDATED" if len(rows)>=10 else "INSUFFICIENT_SAMPLE",
 "unique_companies":len({r["company_code"] for r in rows}),"pdfs_downloaded":len(rows),
 "nonempty_text_pdfs":nonempty_text,"zero_text_pdfs":len(rows)-nonempty_text,
 "failed_documents":len(failures),"parsed_field_nonempty_counts":field_counts,
 "document_type_counts":title_groups,"dates_searched":DATES,
 "caveat":"PASS means only PDF acquisition/sample collection. Parser output is NOT accuracy-validated; each field requires source-PDF ground-truth review. Zero-text PDFs need OCR or alternate extraction."}
(OUT/'summary.json').write_text(json.dumps(summary,ensure_ascii=False,indent=2),encoding='utf-8');print(json.dumps(summary,ensure_ascii=False,indent=2))
if len(rows)<10:raise SystemExit(2)
