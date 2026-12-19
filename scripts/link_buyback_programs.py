"""Link monthly buyback disclosures to a decision/program without merging economic events.

Input JSON: list of disclosure records with:
 disclosure_id, company_code, publication_datetime, event_type
 Optional: explicit_program_id, program_status ("active"|"completed"), relation_type
Output preserves each disclosure and adds program_id, link_method, link_confidence,
program_link_review_required. Heuristic links are never represented as verified links.
"""
import argparse
import hashlib
import json
import pathlib
from collections import defaultdict

RESOLUTION_TYPES = {
    "buyback_resolution", "buyback_resolution_or_announcement",
    "ordinary_market_buyback_announcement", "tostnet_announcement",
    "issuer_tender_offer_announcement",
}
STATUS_TYPES = {
    "ordinary_market_buyback", "market_buyback_status_or_result",
    "tostnet_result", "issuer_tender_offer_result",
    "ordinary_market_buyback_status",
}
NON_PROGRAM_TYPES = {
    "preferred_share_redemption", "shareholder_tender_offer_application",
    "correction_disclosure", "change_disclosure", "treasury_share_cancellation",
}


def _program_id(company_code, resolution_id):
    raw = f"{company_code}:{resolution_id}".encode()
    return "BBP-" + hashlib.sha256(raw).hexdigest()[:16].upper()


def link_programs(records, max_age_days=400):
    grouped = defaultdict(list)
    for row in records:
        grouped[str(row.get("company_code", ""))].append(dict(row))

    output = []
    for company, rows in grouped.items():
        rows.sort(key=lambda r: (r.get("publication_datetime", ""), str(r.get("disclosure_id", ""))))
        active = []
        for row in rows:
            event_type = row.get("event_type", "")
            explicit = row.get("explicit_program_id")
            result = dict(row)
            result.update(program_id=None, link_method="unlinked",
                          link_confidence="none", program_link_review_required=True,
                          relation_type=row.get("relation_type") or "disclosure_event")

            if event_type in NON_PROGRAM_TYPES:
                result["link_method"] = "excluded_event_type"
                result["program_link_review_required"] = False
                output.append(result)
                continue

            if explicit:
                result.update(program_id=str(explicit), link_method="explicit_reference",
                              link_confidence="high", program_link_review_required=False)
                output.append(result)
                continue

            if event_type in RESOLUTION_TYPES:
                # A new resolution starts a new program. Overlap is surfaced, not silently merged.
                overlap = [p for p in active if p["closed"] is False]
                rid = str(row.get("disclosure_id", ""))
                pid = _program_id(company, rid)
                result.update(program_id=pid, link_method="resolution_anchor",
                              link_confidence="high", program_link_review_required=False,
                              relation_type="program_resolution")
                if overlap:
                    result["overlapping_active_programs"] = [p["program_id"] for p in overlap]
                    result["program_link_review_required"] = True
                    result["link_confidence"] = "medium"
                active.append({"program_id": pid, "resolution_date": row.get("publication_datetime", ""),
                               "resolution_id": rid, "closed": False})
                output.append(result)
                continue

            if event_type in STATUS_TYPES:
                # Attach only when there is exactly one plausible active decision.
                candidates = [p for p in active if not p["closed"]]
                if len(candidates) == 1:
                    program = candidates[0]
                    result.update(program_id=program["program_id"],
                                  link_method="latest_active_resolution_heuristic",
                                  link_confidence="low", program_link_review_required=True,
                                  relation_type="program_status_or_execution")
                    age_days = None
                    try:
                        from datetime import datetime
                        d0 = datetime.fromisoformat(program["resolution_date"])
                        d1 = datetime.fromisoformat(row["publication_datetime"])
                        age_days = (d1-d0).days
                    except Exception:
                        pass
                    result["days_since_resolution"] = age_days
                    if age_days is not None and age_days > max_age_days:
                        result.update(program_id=None, link_method="stale_resolution_candidate",
                                      link_confidence="none", program_link_review_required=True)
                    elif row.get("program_status") == "completed" or "終了" in (row.get("title") or "") or "完了" in (row.get("title") or ""):
                        program["closed"] = True
                        result["program_closure_signal"] = True
                elif len(candidates) > 1:
                    result["candidate_program_ids"] = [p["program_id"] for p in candidates]
                    result["link_method"] = "ambiguous_multiple_active_resolutions"
                output.append(result)
                continue

            output.append(result)

    output.sort(key=lambda r: (r.get("publication_datetime", ""), str(r.get("company_code", "")),
                               str(r.get("disclosure_id", ""))))
    return output


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--input", required=True)
    ap.add_argument("--output", required=True)
    ap.add_argument("--max-age-days", type=int, default=400)
    args = ap.parse_args()
    records = json.loads(pathlib.Path(args.input).read_text(encoding="utf-8"))
    result = link_programs(records, args.max_age_days)
    pathlib.Path(args.output).write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps({"input_records": len(records), "output_records": len(result),
                      "linked_records": sum(bool(r.get("program_id")) for r in result),
                      "review_required": sum(bool(r.get("program_link_review_required")) for r in result)},
                     ensure_ascii=False))


if __name__ == "__main__":
    main()
