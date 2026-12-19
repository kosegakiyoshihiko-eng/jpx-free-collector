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
import csv
from collections import defaultdict

RESOLUTION_TYPES = {
    "buyback_resolution", "buyback_resolution_or_announcement",
    "ordinary_market_buyback_announcement", "issuer_tender_offer_announcement",
    "resolution_candidate",
}
STATUS_TYPES = {
    "ordinary_market_buyback", "market_buyback_status_or_result",
    "monthly_status_candidate", "tostnet_announcement", "tostnet_result",
    "issuer_tender_offer_result", "ordinary_market_buyback_status",
    "tender_offer_announcement", "tender_offer_result", "tender_offer_or_application",
}
NON_PROGRAM_TYPES = {
    "preferred_share_redemption", "shareholder_tender_offer_application",
    "correction_disclosure", "change_disclosure", "treasury_share_cancellation",
    "correction", "cancellation", "treasury_share_disposal", "other_self_share_related",
}


def _program_id(company_code, resolution_id):
    raw = f"{company_code}:{resolution_id}".encode()
    return "BBP-" + hashlib.sha256(raw).hexdigest()[:16].upper()


def load_registry(path):
    with pathlib.Path(path).open(encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


def normalize_company_code(value):
    """Normalize 4-digit equity codes and 5-character TDnet codes to the TDnet form."""
    code = str(value or "").strip()
    if len(code) == 4 and code.isdigit():
        return code + "0"
    return code


def registry_match(row, registry):
    company = normalize_company_code(row.get("company_code", ""))
    did = str(row.get("disclosure_id", ""))
    for p in registry:
        if normalize_company_code(p.get("company_code", "")) != company:
            continue
        if did and did == str(p.get("resolution_disclosure_id", "")):
            return "anchor", p
        if did and did == str(p.get("completion_disclosure_id", "")):
            return "completion", p

    # Monthly-source ledgers may carry a canonical issuer|resolution-date
    # key even when their legacy program ID differs from the canonical master.
    # Resolve only an exact normalized key and only when it identifies one row.
    canonical_key = str(row.get("canonical_program_key", "") or "").strip()
    if canonical_key and "|" in canonical_key:
        key_code, key_date = canonical_key.split("|", 1)
        keyed = [p for p in registry
                 if normalize_company_code(p.get("company_code", "")) == normalize_company_code(key_code)
                 and str(p.get("resolution_date", ""))[:10] == key_date[:10]]
        if len(keyed) == 1:
            return "canonical_key", keyed[0]
        if len(keyed) > 1:
            return "ambiguous", keyed

    # If a resolution event has no third-party index ID in the source registry,
    # an exact issuer + official resolution date match can still identify the
    # canonical program. This is stronger than a status-period heuristic.
    event_type = row.get("event_type", "")
    event_date = str(row.get("publication_datetime", ""))[:10]
    if event_type in RESOLUTION_TYPES and event_date:
        anchored = [p for p in registry
                    if normalize_company_code(p.get("company_code", "")) == company
                    and str(p.get("resolution_date", ""))[:10] == event_date]
        if len(anchored) == 1:
            return "resolution_date_anchor", anchored[0]
        if len(anchored) > 1:
            return "ambiguous", anchored

    # Some issuers explicitly identify the governing board resolution in each
    # monthly disclosure title, which is stronger than a date-window heuristic.
    title = str(row.get("title", "") or "")
    import re
    match = re.search(r"(20\d{2})年(\d{1,2})月(\d{1,2})日開催の取締役会決議分", title)
    if match and row.get("event_type", "") in STATUS_TYPES:
        explicit_date = f"{int(match.group(1)):04d}-{int(match.group(2)):02d}-{int(match.group(3)):02d}"
        anchored = [p for p in registry
                    if normalize_company_code(p.get("company_code", "")) == company
                    and str(p.get("resolution_date", ""))[:10] == explicit_date]
        if len(anchored) == 1:
            return "explicit_resolution_date", anchored[0]
        if len(anchored) > 1:
            return "ambiguous", anchored

    date = str(row.get("publication_datetime", ""))[:10]
    matches = [p for p in registry if normalize_company_code(p.get("company_code", "")) == company
               and row.get("event_type", "") in STATUS_TYPES
               and p.get("period_start") and p.get("period_end")
               and p["period_start"] <= date <= p["period_end"]]
    if len(matches) == 1:
        return "period", matches[0]
    if len(matches) > 1:
        return "ambiguous", matches
    return None, None


def link_programs(records, max_age_days=400, registry=None):
    grouped = defaultdict(list)
    for index, row in enumerate(records):
        # Normalize 4-digit listed codes to the five-digit TDnet convention
        # before grouping; otherwise 1234 and 12340 split one issuer's event
        # stream and silently lose heuristic continuity. Missing codes must
        # remain isolated so unrelated unknown issuers can never link together.
        normalized = normalize_company_code(row.get("company_code", ""))
        group_key = normalized if normalized else f"__MISSING_CODE_ROW_{index}"
        grouped[group_key].append(dict(row))

    registry = registry or []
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

            if not normalize_company_code(row.get("company_code", "")):
                result.update(link_method="missing_company_code",
                              link_confidence="none", program_link_review_required=True)
                output.append(result)
                continue

            if event_type in NON_PROGRAM_TYPES:
                result["link_method"] = "excluded_event_type"
                result["program_link_review_required"] = False
                output.append(result)
                continue

            if explicit:
                explicit_id = str(explicit).strip()
                if registry:
                    explicit_programs = [p for p in registry if str(p.get("program_id", "")).strip() == explicit_id]
                    if len(explicit_programs) != 1:
                        result.update(program_id=None, candidate_program_id=explicit_id,
                                      link_method="explicit_reference_missing_or_ambiguous_registry_program",
                                      link_confidence="none", program_link_review_required=True)
                    elif normalize_company_code(explicit_programs[0].get("company_code", "")) != normalize_company_code(row.get("company_code", "")):
                        result.update(program_id=None, candidate_program_id=explicit_id,
                                      link_method="explicit_reference_company_code_mismatch",
                                      link_confidence="none", program_link_review_required=True)
                    else:
                        source_level = str(explicit_programs[0].get("source_level") or explicit_programs[0].get("source_status", "")).lower()
                        provisional = (
                            str(row.get("source_reconciliation_required", "")).strip().lower() in {"true", "1", "yes"}
                            or any(marker in source_level for marker in (
                                "provisional_metadata_link_only", "actual_totals_unverified",
                                "actual_amount_unverified", "amount_unverified", "actual_shares_unverified", "shares_verified_amount_unverified",
                                "monthly_actuals_unverified"
                            ))
                        )
                        result.update(
                            program_id=explicit_id,
                            link_method=("explicit_reference_registry_validated_provisional"
                                         if provisional else "explicit_reference_registry_validated"),
                            link_confidence="low" if provisional else "high",
                            program_link_review_required=provisional
                        )
                else:
                    result.update(program_id=explicit_id, candidate_program_id=explicit_id,
                                  link_method="explicit_reference_without_registry_review",
                                  link_confidence="medium", program_link_review_required=True)
                output.append(result)
                continue

            match_kind, match_value = registry_match(row, registry) if registry else (None, None)
            if match_kind == "anchor":
                source_level = str(match_value.get("source_level") or match_value.get("source_status", "")).lower()
                provisional = (
                    str(row.get("source_reconciliation_required", "")).strip().lower() in {"true", "1", "yes"}
                    or any(marker in source_level for marker in (
                        "provisional_metadata_link_only", "actual_totals_unverified",
                        "actual_amount_unverified", "amount_unverified", "actual_shares_unverified", "shares_verified_amount_unverified",
                        "monthly_actuals_unverified", "title_metadata_candidate_only",
                        "candidate_unverified"
                    ))
                )
                result.update(program_id=match_value["program_id"], link_method="verified_registry_resolution_anchor",
                              link_confidence="low" if provisional else "high",
                              program_link_review_required=provisional,
                              relation_type="program_resolution")
                # Keep registry-backed anchors in the same active-resolution
                # state as title-only anchors so later period-only links can
                # detect overlap with a newer decision.
                try:
                    from datetime import datetime
                    anchor_dt = datetime.fromisoformat(row["publication_datetime"])
                    active.append({"program_id": match_value["program_id"], "date": anchor_dt,
                                   "resolution_date": row["publication_datetime"],
                                   "resolution_id": str(row.get("disclosure_id", "")), "closed": False})
                except Exception:
                    result["program_link_review_required"] = True
                output.append(result)
                continue
            if match_kind == "verified_registry_period_match":
                # A verified registry period must not silently override a newer
                # overlapping resolution seen in the event stream. If any active
                # anchor conflicts with the period match, retain ambiguity.
                published_at = datetime.fromisoformat(row["publication_datetime"])
                active_now = [a for a in active if not a.get("closed") and
                              (published_at - a["date"]).days <= max_age_days]
                active_ids = {str(a.get("program_id", "")) for a in active_now}
                registry_pid = str(match_value.get("program_id", ""))
                if active_ids and (len(active_ids) > 1 or registry_pid not in active_ids):
                    candidates = sorted(active_ids | {registry_pid})
                    result.update(program_id=None,
                                  candidate_program_ids=";".join(candidates),
                                  link_method="ambiguous_registry_period_vs_active_resolution",
                                  link_confidence="none",
                                  program_link_review_required=True)
                    output.append(result)
                    continue
            if match_kind == "canonical_key":
                source_level = str(match_value.get("source_level") or match_value.get("source_status", "")).lower()
                provisional = (
                    str(row.get("source_reconciliation_required", "")).strip().lower() in {"true", "1", "yes"}
                    or any(marker in source_level for marker in (
                        "provisional_metadata_link_only", "actual_totals_unverified",
                        "actual_amount_unverified", "amount_unverified", "actual_shares_unverified", "shares_verified_amount_unverified",
                        "monthly_actuals_unverified"
                    ))
                )
                result.update(
                    program_id=match_value["program_id"],
                    link_method="canonical_issuer_resolution_key_match",
                    link_confidence="low" if provisional else "medium",
                    program_link_review_required=True,
                    relation_type="program_status_or_execution"
                )
                if "終了" in (row.get("title") or "") or "完了" in (row.get("title") or ""):
                    result["program_closure_signal"] = True
                output.append(result)
                continue
            if match_kind == "resolution_date_anchor":
                source_level = str(match_value.get("source_level") or match_value.get("source_status", "")).lower()
                provisional = any(marker in source_level for marker in (
                    "provisional_metadata_link_only", "actual_totals_unverified",
                    "actual_amount_unverified", "amount_unverified", "actual_shares_unverified", "shares_verified_amount_unverified",
                    "monthly_actuals_unverified", "title_metadata_candidate_only",
                    "candidate_unverified"
                ))
                result.update(program_id=match_value["program_id"],
                              link_method="verified_registry_resolution_date_match",
                              link_confidence="low" if provisional else "high",
                              program_link_review_required=provisional,
                              relation_type="program_resolution")
                try:
                    from datetime import datetime
                    anchor_dt = datetime.fromisoformat(row["publication_datetime"])
                    active.append({"program_id": match_value["program_id"], "date": anchor_dt,
                                   "resolution_date": row["publication_datetime"],
                                   "resolution_id": str(row.get("disclosure_id", "")), "closed": False})
                except Exception:
                    result["program_link_review_required"] = True
                output.append(result)
                continue
            if match_kind == "ambiguous":
                candidates = match_value if isinstance(match_value, list) else []
                result.update(program_id=None,
                              candidate_program_ids=";".join(str(p.get("program_id", "")) for p in candidates),
                              link_method="ambiguous_registry_match",
                              link_confidence="none",
                              program_link_review_required=True)
                output.append(result)
                continue
            if match_kind == "completion":
                for active_program in active:
                    if str(active_program.get("program_id", "")) == str(match_value.get("program_id", "")):
                        active_program["closed"] = True
                result.update(program_id=match_value["program_id"], link_method="verified_registry_completion",
                              link_confidence="high", program_link_review_required=False,
                              relation_type="program_status_or_execution", program_closure_signal=True)
                output.append(result)
                continue
            if match_kind == "explicit_resolution_date":
                source_level = str(match_value.get("source_level") or match_value.get("source_status", "")).lower()
                provisional = any(marker in source_level for marker in (
                    "provisional_metadata_link_only", "actual_totals_unverified",
                    "actual_amount_unverified", "amount_unverified", "actual_shares_unverified", "shares_verified_amount_unverified",
                    "monthly_actuals_unverified", "title_metadata_candidate_only",
                    "candidate_unverified"
                ))
                result.update(program_id=match_value["program_id"],
                              link_method="explicit_resolution_date_in_title",
                              link_confidence="medium" if not provisional else "low",
                              program_link_review_required=True,
                              relation_type="program_status_or_execution")
                if "終了" in (row.get("title") or "") or "完了" in (row.get("title") or ""):
                    result["program_closure_signal"] = True
                output.append(result)
                continue
            if match_kind == "period":
                # A date-window match cannot override a newer overlapping
                # decision in the same issuer event stream. Only an explicit
                # canonical key or resolution-date reference can disambiguate.
                try:
                    from datetime import datetime
                    published_at = datetime.fromisoformat(row["publication_datetime"])
                    active_now = [a for a in active if not a.get("closed")
                                  and (published_at - a["date"]).days <= max_age_days]
                except Exception:
                    active_now = []
                active_ids = {str(a.get("program_id", "")) for a in active_now}
                registry_pid = str(match_value.get("program_id", ""))
                if active_ids and (len(active_ids) > 1 or registry_pid not in active_ids):
                    result.update(program_id=None,
                                  candidate_program_ids=";".join(sorted(active_ids | {registry_pid})),
                                  link_method="ambiguous_registry_period_vs_active_resolution",
                                  link_confidence="none", program_link_review_required=True)
                    output.append(result)
                    continue
                source_level = str(match_value.get("source_level") or match_value.get("source_status", "")).lower()
                provisional = (
                    str(row.get("source_reconciliation_required", "")).strip().lower() in {"true", "1", "yes"}
                    or any(marker in source_level for marker in (
                        "provisional_metadata_link_only", "actual_totals_unverified",
                        "actual_amount_unverified", "amount_unverified", "actual_shares_unverified", "shares_verified_amount_unverified",
                        "monthly_actuals_unverified", "title_metadata_candidate_only",
                        "candidate_unverified"
                    ))
                )
                tender_leg = event_type in {"tender_offer_result", "issuer_tender_offer_result",
                                             "tender_offer_announcement", "tender_offer_or_application"}
                result.update(
                    program_id=match_value["program_id"],
                    link_method=("verified_registry_period_match_tender_offer_review"
                                 if tender_leg else "verified_registry_period_match"),
                    link_confidence="low" if (provisional or tender_leg) else "high",
                    program_link_review_required=bool(provisional or tender_leg),
                    relation_type="program_status_or_execution"
                )
                if "終了" in (row.get("title") or "") or "完了" in (row.get("title") or ""):
                    result["program_closure_signal"] = True
                output.append(result)
                continue
            if match_kind == "ambiguous":
                result.update(link_method="ambiguous_multiple_registry_programs",
                              candidate_program_ids=[p["program_id"] for p in match_value])
                output.append(result)
                continue

            if event_type in RESOLUTION_TYPES:
                # A new resolution starts a new program. Overlap is surfaced, not silently merged.
                overlap = [p for p in active if p["closed"] is False]
                rid = str(row.get("disclosure_id", ""))
                pid = _program_id(company, rid)
                # A title-screened resolution is only a candidate anchor.
                # It becomes high-confidence only when registry_match() found
                # an issuer/PDF-reviewed canonical registry entry above.
                result.update(program_id=pid, candidate_program_id=pid,
                              link_method="title_candidate_resolution_anchor",
                              link_confidence="low", program_link_review_required=True,
                              relation_type="program_resolution")
                if overlap:
                    result["overlapping_active_programs"] = [p["program_id"] for p in overlap]
                    result["program_link_review_required"] = True
                    result["link_confidence"] = "low"
                try:
                    from datetime import datetime
                    active_date = datetime.fromisoformat(row["publication_datetime"])
                except Exception:
                    active_date = None
                active.append({"program_id": pid, "date": active_date,
                               "resolution_date": row.get("publication_datetime", ""),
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
    ap.add_argument("--registry")
    args = ap.parse_args()
    records = json.loads(pathlib.Path(args.input).read_text(encoding="utf-8"))
    registry = load_registry(args.registry) if args.registry else None
    result = link_programs(records, args.max_age_days, registry)
    pathlib.Path(args.output).write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps({"input_records": len(records), "output_records": len(result),
                      "linked_records": sum(bool(r.get("program_id")) for r in result),
                      "review_required": sum(bool(r.get("program_link_review_required")) for r in result)},
                     ensure_ascii=False))


if __name__ == "__main__":
    main()
