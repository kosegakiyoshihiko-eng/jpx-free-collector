import csv
import gzip
import hashlib
import importlib.util
import json
import tempfile
from pathlib import Path

spec = importlib.util.spec_from_file_location(
    "official_tdnet_audit", "scripts/audit_tdnet_official_index.py"
)
mod = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mod)

official = [
    {"DiscNo":"20240607150000","Code":"17120","Name":"A社",
     "DiscDate":"2024-06-07","DiscTime":"15:00","Title":"自己株式の取得状況に関するお知らせ",
     "DiscStatus":"","RevNo":"1"},
    {"DiscNo":"20240607153000","Code":"22220","Name":"B社",
     "DiscDate":"2024-06-07","DiscTime":"15:30","Title":"自己株式の取得終了に関するお知らせ",
     "DiscStatus":"revision","RevNo":"2"},
    {"DiscNo":"20240607160000","Code":"33330","Name":"C社",
     "DiscDate":"2024-06-07","DiscTime":"","Title":"自己株式取得に係る事項の決定",
     "DiscStatus":"delete","RevNo":"1"},
    {"DiscNo":"20240607161000","Code":"44440","Name":"D社",
     "DiscDate":"2024-06-07","DiscTime":"16:10","Title":"自己株式の市場買付に関するお知らせ",
     "DiscStatus":"","RevNo":"1"},
    {"DiscNo":"20240607162000","Code":"55550","Name":"E社",
     "DiscDate":"2024-06-07","DiscTime":"16:20","Title":"自己株式の市場買付に関するお知らせ",
     "DiscStatus":"","RevNo":"1"},
    {"DiscNo":"20240607162100","Code":"55550","Name":"E社",
     "DiscDate":"2024-06-07","DiscTime":"16:21","Title":"自己株式の市場買付に関するお知らせ",
     "DiscStatus":"","RevNo":"1"},
]
third = [
    {"id":"legacy-1","company_code":"17120","company_name":"A社",
     "publication_datetime":"2024-06-07 15:01:00","title":"自己株式の取得状況に関するお知らせ"},
    {"id":"legacy-2","company_code":"22220","company_name":"B社",
     "publication_datetime":"2024-06-07 15:30:00","title":"自己株式の取得状況に関するお知らせ"},
    {"id":"legacy-3","company_code":"66660","company_name":"F社",
     "publication_datetime":"2024-06-07 16:30:00","title":"自己株式の取得状況に関するお知らせ"},
    {"id":"legacy-4","company_code":"77770","company_name":"G社",
     "publication_datetime":"2024-06-07 16:40:00","title":"決算短信"},
]

with tempfile.TemporaryDirectory() as td:
    root=Path(td)
    out=root/"out"
    summary=mod.reconcile(official,third,out)
    assert summary["official_rows_parsed"]==6
    assert summary["third_party_rows_parsed"]==4
    assert summary["exact_match_rows"]==1
    assert summary["exact_match_timestamp_differences"]==1
    assert summary["official_only_rows"]==5
    assert summary["third_party_only_rows"]==3
    assert summary["ambiguous_multiplicity_keys"]==1
    assert summary["fuzzy_title_diagnostics"]>=1
    assert summary["official_rows_with_time"]==5
    assert summary["official_rows_date_only"]==1
    assert summary["official_disc_status_counts"]["revision"]==1
    assert summary["official_disc_status_counts"]["delete"]==1
    assert summary["official_buyback_only_rows"]==5

    diff=list(csv.DictReader((out/"tdnet_timestamp_differences.csv").open(encoding="utf-8-sig")))
    assert diff[0]["delta_seconds"]=="-60"
    amb=list(csv.DictReader((out/"tdnet_ambiguous_matches.csv").open(encoding="utf-8-sig")))
    assert any(x["code"]=="55550" and x["official_count"]=="2" for x in amb)

    # The official/third-party IDs are kept as separate namespaces and are not forced equal.
    official_only=list(csv.DictReader((out/"tdnet_official_only.csv").open(encoding="utf-8-sig")))
    assert any(x["source_id"]=="20240607160000" and x["time_source"]=="DATE_ONLY" for x in official_only)

    # Output contains metadata only; no document body or market price values.
    for p in out.iterdir():
        if p.is_file():
            s=p.read_text(encoding="utf-8-sig")
            assert "OHLCV" not in s or "No OHLCV" in s
            assert "PDF_BODY_SECRET" not in s

    # JSON input format supported.
    json_path=root/"official.json"
    json_path.write_text(json.dumps({"data":official},ensure_ascii=False),encoding="utf-8")
    assert len(mod.load_rows(json_path))==6

    gzip_path=root/"official.csv.gz"
    with gzip.open(gzip_path,"wt",encoding="utf-8-sig",newline="") as f:
        w=csv.DictWriter(f,fieldnames=list(official[0]));w.writeheader();w.writerows(official)
    assert len(mod.load_rows(gzip_path))==6

    # Source files remain unchanged.
    official_path=root/"official.csv"
    with official_path.open("w",encoding="utf-8-sig",newline="") as f:
        w=csv.DictWriter(f,fieldnames=list(official[0]));w.writeheader();w.writerows(official)
    before=hashlib.sha256(official_path.read_bytes()).hexdigest()
    mod.load_rows(official_path)
    after=hashlib.sha256(official_path.read_bytes()).hexdigest()
    assert before==after

print("PASS: official TDnet index reconciliation, exact match, timestamp delta, official-only, third-party-only, fuzzy diagnostic, duplicate multiplicity, revision/delete, date-only, JSON/CSV and source immutability")
