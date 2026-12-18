import pathlib, sys, json
sys.path.insert(0,"scripts")
from parse_buyback_fields import parse
from extract_buyback_events import extract_event

ROOT=pathlib.Path("buyback_holdout")
rows=json.loads((ROOT/"holdout_results.json").read_text(encoding="utf-8"))
goldens={
 "1302025":{"period_shares":191400,"period_amount":518634900,"cumulative_shares":1000000,"cumulative_amount":2859650800,"resolution_limit_shares":1000000,"resolution_limit_amount":3000000000},
 "1302009":{"actual_shares":235100,"actual_amount":38482700,"period_shares":235100,"period_amount":38482700,"cumulative_shares":1200000,"cumulative_amount":210063500,"resolution_limit_shares":1200000,"resolution_limit_amount":280000000},
 "1301974":{"actual_shares":116700,"actual_amount":195649100,"period_shares":116700,"period_amount":195649100,"cumulative_amount":999853100},
 "1301935":{"period_shares":68400,"period_amount":65778600,"cumulative_shares":100000,"cumulative_amount":94009400,"resolution_limit_shares":100000,"resolution_limit_amount":130000000},
 "1300942":{"period_shares":2168400,"period_amount":1689919700,"cumulative_shares":5118400,"cumulative_amount":3999980000,"resolution_limit_shares":5800000,"resolution_limit_amount":4000000000},
 "1300846":{"period_shares":18100,"period_amount":67768500,"cumulative_shares":542000,"cumulative_amount":1799919000,"resolution_limit_shares":900000,"resolution_limit_amount":1800000000},
 "1300863":{"period_shares":45800,"period_amount":48698600,"cumulative_shares":936600,"cumulative_amount":999990700,"resolution_limit_shares":1100000,"resolution_limit_amount":1000000000},
 "1300759":{"period_shares":740900,"period_amount":3640996597,"cumulative_shares":6225300,"cumulative_amount":25998822788,"resolution_limit_shares":12000000,"resolution_limit_amount":26000000000},
 "1300755":{"period_shares":40100,"period_amount":142964000,"cumulative_shares":530000,"cumulative_amount":1735576000,"resolution_limit_shares":530000,"resolution_limit_amount":2000000000},
 "1301029":{"actual_shares":216900,"actual_amount":1770150400,"period_shares":216900,"period_amount":1770150400,"resolution_limit_shares":2000000,"resolution_limit_amount":10000000000}
}
for doc_id,expected in goldens.items():
    text=(ROOT/(doc_id+".txt")).read_text(encoding="utf-8")
    row=next(x for x in rows if str(x["id"])==doc_id)
    event=extract_event(row["title"],text)
    parsed=parse(text)
    for key,value in expected.items():
        if key=="actual_shares":
            got=event["actual_shares"]
        elif key=="actual_amount":
            got=event["actual_amount_yen"]
        else:
            got=parsed.get(key)
        assert got is not None and got["value"]==value,(doc_id,key,value,got)
print("PASS: 10 further source-PDF ground-truth audits; total independent manual audits = 30")
