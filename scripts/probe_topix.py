import csv, datetime as dt, json, pathlib, sys, time, urllib.error, urllib.parse, urllib.request

OUT = pathlib.Path("topix_probe")
OUT.mkdir(exist_ok=True)
START = dt.date(2022, 4, 1)
END = dt.date.today()
period1 = int(dt.datetime.combine(START, dt.time(), tzinfo=dt.timezone.utc).timestamp())
period2 = int(dt.datetime.combine(END + dt.timedelta(days=1), dt.time(), tzinfo=dt.timezone.utc).timestamp())

results = []

def yahoo():
    url = (
        "https://query1.finance.yahoo.com/v8/finance/chart/998405.T?"
        + urllib.parse.urlencode({"period1":period1,"period2":period2,"interval":"1d","events":"history"})
    )
    req = urllib.request.Request(url, headers={"User-Agent":"Mozilla/5.0 (compatible; JPXResearch/1.0)","Accept":"application/json"})
    with urllib.request.urlopen(req, timeout=30) as res:
        payload = json.loads(res.read().decode("utf-8"))
    chart = payload.get("chart", {})
    if chart.get("error"):
        raise RuntimeError(str(chart["error"]))
    result = chart.get("result") or []
    if not result:
        raise RuntimeError("Yahoo chart returned no result")
    x = result[0]
    timestamps = x.get("timestamp") or []
    quote = (x.get("indicators",{}).get("quote") or [{}])[0]
    closes = quote.get("close") or []
    rows=[]
    for ts, close in zip(timestamps, closes):
        if close is None:
            continue
        day=dt.datetime.fromtimestamp(ts,dt.timezone.utc).date()
        if START <= day <= END:
            rows.append((day.isoformat(),float(close)))
    return rows, {"symbol":"998405.T","exchange":x.get("meta",{}).get("exchangeName"),"currency":x.get("meta",{}).get("currency"),"timezone":x.get("meta",{}).get("exchangeTimezoneName"),"provider":"Yahoo Finance chart endpoint"}

def stooq():
    url="https://stooq.com/q/d/l/?"+urllib.parse.urlencode({"s":"^tpx","d1":START.strftime("%Y%m%d"),"d2":END.strftime("%Y%m%d"),"i":"d"})
    req=urllib.request.Request(url,headers={"User-Agent":"Mozilla/5.0 (compatible; JPXResearch/1.0)"})
    with urllib.request.urlopen(req,timeout=30) as res:
        text=res.read().decode("utf-8-sig")
    if "Date,Open,High,Low,Close" not in text[:300]:
        raise RuntimeError("Stooq response is not a normal OHLCV CSV; possible API-key/access gate: "+text[:180])
    rows=[]
    reader=csv.DictReader(text.splitlines())
    for r in reader:
        day=dt.date.fromisoformat(r["Date"])
        if START <= day <= END and r.get("Close"):
            rows.append((day.isoformat(),float(r["Close"])))
    return rows, {"symbol":"^TPX","provider":"Stooq CSV endpoint"}

for name, fn in [("yahoo",yahoo),("stooq",stooq)]:
    try:
        rows, meta=fn()
        dates=[r[0] for r in rows]
        if not rows:
            raise RuntimeError("zero rows")
        if len(dates)!=len(set(dates)):
            raise RuntimeError("duplicate dates")
        if any(v<=0 for _,v in rows):
            raise RuntimeError("non-positive close")
        (OUT/f"{name}_topix_daily.csv").write_text("Date,Close\n"+"".join(f"{d},{v:.6f}\n" for d,v in rows),encoding="utf-8")
        results.append({"source":name,"status":"PASS","rows":len(rows),"first_date":dates[0],"last_date":dates[-1],"metadata":meta})
    except Exception as e:
        results.append({"source":name,"status":"UNAVAILABLE","error":str(e)[:500]})

summary={"period_start":START.isoformat(),"period_end":END.isoformat(),"results":results,
         "selection_rule":"Do not accept a source solely because it returns rows. Confirm exact TOPIX symbol, date coverage, close field, timezone, adjustments/corrections, and cross-source sample agreement before using in research."}
(OUT/"probe_summary.json").write_text(json.dumps(summary,ensure_ascii=False,indent=2),encoding="utf-8")
print(json.dumps(summary,ensure_ascii=False,indent=2))
if not any(x["status"]=="PASS" for x in results):
    sys.exit(1)
