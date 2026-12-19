#!/usr/bin/env python3
"""Join verified incremental buyback execution disclosures to lagged market data.

Important:
- Never use cumulative buyback totals as monthly execution amounts.
- Only rows with amount_verified=true and period_actual_amount_yen are eligible.
- Market capitalization must be dated strictly before the disclosure date.
- J-Quants valuation is normally updated around 16:30 JST; exact per-record availability timestamps are not supplied.
- Entry uses the next issuer trading session, not necessarily the first same-day executable opportunity.
- This creates an event-to-market-data join; it does not calculate future returns.
"""
import argparse
import csv
from datetime import date, datetime
from pathlib import Path


def read_csv(path):
    with Path(path).open(encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


def as_date(value):
    return date.fromisoformat(str(value)[:10])


def market_data_code(value):
    code = str(value or "").strip().upper()
    return code + "0" if len(code) == 4 and code.isdigit() else code


def event_market_data_code(event):
    return market_data_code(event.get("market_data_code") or event.get("company_code"))


def positive_float(value, field):
    try:
        x = float(str(value).replace(",", ""))
    except (TypeError, ValueError):
        raise ValueError(f"invalid {field}: {value!r}")
    if x <= 0:
        raise ValueError(f"non-positive {field}: {value!r}")
    return x


def has_executable_daily_bar(row):
    """Daily-bar proxy only: require positive open and positive traded volume."""
    try:
        positive_float(row.get("open", ""), "entry_open")
        positive_float(row.get("volume", ""), "entry_volume")
        return True
    except ValueError:
        return False


def unique_index(rows, keys, label):
    out = {}
    for row in rows:
        key = tuple(row[k] for k in keys)
        if key in out:
            raise ValueError(f"duplicate {label} key: {key}")
        out[key] = row
    return out


def build_join(events, prices, valuations, max_mcap_age_days=7):
    price_index = {}
    for row in prices:
        code = market_data_code(row.get("company_code"))
        key = (code, row["date"])
        if key in price_index:
            raise ValueError(f"duplicate price key: {key}")
        price_index[key] = row
    valuation_index = {}
    for row in valuations:
        code = market_data_code(row.get("company_code"))
        key = (code, row["date"])
        if key in valuation_index:
            raise ValueError(f"duplicate valuation key: {key}")
        valuation_index[key] = row

    price_dates = {}
    for row in prices:
        if not has_executable_daily_bar(row):
            continue
        code = market_data_code(row.get("company_code"))
        price_dates.setdefault(code, []).append(as_date(row["date"]))
    for code in price_dates:
        price_dates[code] = sorted(set(price_dates[code]))

    valuations_by_code = {}
    for row in valuations:
        code = market_data_code(row.get("company_code"))
        valuations_by_code.setdefault(code, []).append(row)
    for code in valuations_by_code:
        valuations_by_code[code].sort(key=lambda r: as_date(r["date"]))

    results = []
    for event in sorted(events, key=lambda r: (r["publication_datetime"], event_market_data_code(r), r.get("disclosure_id", ""))):
        event_date = as_date(event["publication_datetime"])
        code = event_market_data_code(event)
        row = {
            "disclosure_id": event.get("disclosure_id", ""),
            "program_id": event.get("program_id", ""),
            "company_code": event.get("company_code", ""),
            "market_data_code": code,
            "publication_datetime": event["publication_datetime"],
            "event_date": event_date.isoformat(),
            "period_actual_amount_yen": event.get("period_actual_amount_yen", ""),
            "amount_verified": str(event.get("amount_verified", "")).lower() == "true",
            "status": "",
            "market_cap_asof_date": "",
            "market_cap_yen": "",
            "market_cap_source": "J-Quants /equities/valuation MktCap (million yen)",
            "market_cap_update_time_estimate_jst": "",
            "market_cap_availability_status": "NOT_YET_JOINED",
            "market_cap_availability_rule": "daily update around 16:30 JST on valuation date; exact per-record availability timestamp is not provided; event-date valuation is excluded",
            "buyback_amount_to_market_cap": "",
            "entry_date": "",
            "entry_open": "",
            "entry_close": "",
            "entry_volume": "",
            "entry_policy": "next_issuer_session_with_positive_volume_daily_bar_conservative",
            "entry_executability_status": "NOT_YET_JOINED",
            "entry_rule": "first issuer session strictly after disclosure date with positive open and positive volume; daily-bar proxy, not proof of an actual order fill; not necessarily the first executable session if disclosure is before market close"
        }
        if not row["amount_verified"]:
            row["status"] = "excluded_amount_unverified"
            results.append(row)
            continue
        if not event.get("period_actual_amount_yen", "").strip():
            row["status"] = "excluded_incremental_amount_missing"
            results.append(row)
            continue
        amount = positive_float(event["period_actual_amount_yen"], "period_actual_amount_yen")

        eligible_caps = [v for v in valuations_by_code.get(code, []) if as_date(v["date"]) < event_date]
        if not eligible_caps:
            row["status"] = "missing_lagged_market_cap"
            results.append(row)
            continue
        cap = eligible_caps[-1]
        cap_date = as_date(cap["date"])
        if (event_date - cap_date).days > max_mcap_age_days:
            row["status"] = "stale_lagged_market_cap"
            results.append(row)
            continue
        cap_yen = positive_float(cap["market_cap_million_yen"], "market_cap_million_yen") * 1_000_000
        row["market_cap_asof_date"] = cap_date.isoformat()
        row["market_cap_yen"] = round(cap_yen, 2)
        row["market_cap_update_time_estimate_jst"] = cap_date.isoformat() + " 16:30:00"
        row["market_cap_availability_status"] = "PRIOR_SESSION_CLOSE_ESTIMATED_AVAILABLE_BEFORE_EVENT_DATE"
        row["buyback_amount_to_market_cap"] = amount / cap_yen

        later_dates = [d for d in price_dates.get(code, []) if d > event_date]
        if not later_dates:
            row["status"] = "missing_next_session_executable_daily_bar"
            row["entry_executability_status"] = "NO_POST_EVENT_BAR_WITH_POSITIVE_OPEN_AND_VOLUME"
            results.append(row)
            continue
        entry_date = later_dates[0]
        entry = price_index[(code, entry_date.isoformat())]
        row["entry_date"] = entry_date.isoformat()
        row["entry_open"] = entry.get("open", "")
        row["entry_close"] = entry.get("close", "")
        row["entry_volume"] = entry.get("volume", "")
        row["entry_executability_status"] = "POSITIVE_VOLUME_DAILY_BAR_PROXY_NOT_ACTUAL_ORDER_EXECUTION"
        row["status"] = "joined"
        results.append(row)
    return results


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--events", required=True)
    ap.add_argument("--prices", required=True)
    ap.add_argument("--valuations", required=True)
    ap.add_argument("--output", required=True)
    args = ap.parse_args()
    rows = build_join(read_csv(args.events), read_csv(args.prices), read_csv(args.valuations))
    if rows:
        with Path(args.output).open("w", encoding="utf-8-sig", newline="") as f:
            w = csv.DictWriter(f, fieldnames=list(rows[0]))
            w.writeheader()
            w.writerows(rows)
    print({"events": len(rows), "joined": sum(r["status"] == "joined" for r in rows),
           "excluded_or_missing": sum(r["status"] != "joined" for r in rows)})


if __name__ == "__main__":
    main()
