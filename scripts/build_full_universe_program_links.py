#!/usr/bin/env python3
"""Build a local-only candidate program master and event-link ledger.

Inputs are the sequential PIT event CSV and the source-reviewed canonical
program registry. Outputs remain in the caller's local output directory.
No network access, PDF download, raw-data upload, or trade/backtest decision is
performed. Title-only anchors remain low-confidence and review-required.
"""
import argparse
import csv
import json
import sys
from collections import Counter, defaultdict
from pathlib import Path

# Support both direct CLI execution and importlib-based test loading.
_SCRIPT_DIR = str(Path(__file__).resolve().parent)
if _SCRIPT_DIR not in sys.path:
    sys.path.insert(0, _SCRIPT_DIR)

from link_buyback_programs import link_programs, RESOLUTION_TYPES


def read_csv(path):
    with Path(path).open(encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


def write_csv(path, rows):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    if not rows:
        path.write_text("", encoding="utf-8")
        return
    fields = list(dict.fromkeys(k for row in rows for k in row))
    with path.open("w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=fields, extrasaction="ignore")
        w.writeheader()
        w.writerows(rows)


def build(events_in, registry, output_dir):
    events = []
    for source in events_in:
        row = dict(source)
        did = str(row.get("disclosure_id") or row.get("id") or "").strip()
        if not did:
            raise ValueError("event row has blank disclosure id")
        row["disclosure_id"] = did
        events.append(row)

    ids = [r["disclosure_id"] for r in events]
    if len(ids) != len(set(ids)):
        dup = [x for x, n in Counter(ids).items() if n > 1]
        raise ValueError(f"duplicate disclosure IDs in input: {dup[:20]}")

    registry_by_id = {}
    for row in registry:
        pid = str(row.get("program_id", "")).strip()
        if not pid:
            raise ValueError("canonical registry contains blank program_id")
        if pid in registry_by_id:
            raise ValueError(f"duplicate canonical program_id: {pid}")
        registry_by_id[pid] = row

    linked = link_programs(events, registry=registry)
    linked.sort(key=lambda r: (
        str(r.get("publication_datetime", "")),
        str(r.get("company_code", "")),
        str(r.get("disclosure_id", ""))
    ))

    program_by_id = {}
    for row in linked:
        if row.get("event_type") not in RESOLUTION_TYPES or not row.get("program_id"):
            continue
        pid = str(row["program_id"])
        if pid in program_by_id:
            # A duplicate program ID can only be emitted if multiple source
            # resolution rows were forced to the same canonical registry entry.
            # Keep the first anchor and expose the duplicate count for QA.
            program_by_id[pid]["resolution_anchor_duplicate_count"] += 1
            continue
        source_level = (
            registry_by_id.get(pid, {}).get("source_level") or registry_by_id.get(pid, {}).get("source_status", "")
            if pid in registry_by_id else "title_metadata_candidate_only"
        )
        program_by_id[pid] = {
            "program_id": pid,
            "company_code": row.get("company_code", ""),
            "company_name": row.get("company_name", ""),
            "resolution_disclosure_id": row.get("disclosure_id", ""),
            "resolution_publication_datetime": row.get("publication_datetime", ""),
            "resolution_title": row.get("title", ""),
            "resolution_link_method": row.get("link_method", ""),
            "resolution_link_confidence": row.get("link_confidence", ""),
            "program_link_review_required": row.get("program_link_review_required", True),
            "canonical_registry_match": str(pid in registry_by_id).lower(),
            "source_level": source_level,
            "resolution_anchor_duplicate_count": 0,
            "pitr_ready": registry_by_id.get(pid, {}).get("pitr_ready", "false"),
            "price_join_ready": registry_by_id.get(pid, {}).get("price_join_ready", "false"),
            "backtest_allowed": registry_by_id.get(pid, {}).get("backtest_allowed", "false"),
        }

    # Preserve every source-reviewed canonical program, including programs
    # with no event row in the supplied candidate panel. Absence from the
    # candidate panel is a coverage state, not proof that the program did not exist.
    for pid, registry_row in registry_by_id.items():
        if pid in program_by_id:
            continue
        program_by_id[pid] = {
            "program_id": pid,
            "company_code": registry_row.get("company_code", ""),
            "company_name": registry_row.get("company_name", ""),
            "resolution_disclosure_id": registry_row.get("resolution_disclosure_id", ""),
            "resolution_publication_datetime": registry_row.get("resolution_date", ""),
            "resolution_title": "",
            "resolution_link_method": "canonical_registry_only_no_candidate_event",
            "resolution_link_confidence": "none",
            "program_link_review_required": True,
            "canonical_registry_match": "true",
            "source_level": registry_row.get("source_level") or registry_row.get("source_status", ""),
            "resolution_anchor_duplicate_count": 0,
            "pitr_ready": registry_row.get("pitr_ready", "false"),
            "price_join_ready": registry_row.get("price_join_ready", "false"),
            "backtest_allowed": registry_row.get("backtest_allowed", "false"),
        }

    event_types = Counter(str(r.get("event_type", "") or "blank") for r in linked)
    methods = Counter(str(r.get("link_method", "") or "blank") for r in linked)
    confidence = Counter(str(r.get("link_confidence", "") or "blank") for r in linked)
    linked_rows = [r for r in linked if r.get("program_id")]
    registry_linked = [r for r in linked if r.get("program_id") in registry_by_id]
    ambiguous = [r for r in linked if "ambiguous" in str(r.get("link_method", ""))]
    review_required = [r for r in linked if str(r.get("program_link_review_required", "")).lower() == "true"]
    excluded = [r for r in linked if r.get("link_method") == "excluded_event_type"]

    summary = {
        "schema_version": "1.0",
        "input_event_rows": len(events),
        "unique_disclosure_ids": len(set(ids)),
        "duplicate_disclosure_ids": len(ids) - len(set(ids)),
        "canonical_registry_rows": len(registry),
        "resolution_candidate_event_rows": sum(r.get("event_type") in RESOLUTION_TYPES for r in events),
        "program_candidate_master_rows": len(program_by_id),
        "canonical_registry_programs_linked": len({r["program_id"] for r in registry_linked}),
        "canonical_registry_programs_total": len(registry_by_id),
        "canonical_registry_programs_matched": sum(pid in program_by_id and
            program_by_id[pid]["resolution_link_method"] != "canonical_registry_only_no_candidate_event"
            for pid in registry_by_id),
        "canonical_registry_programs_without_candidate_event": sum(
            program_by_id[pid]["resolution_link_method"] == "canonical_registry_only_no_candidate_event"
            for pid in registry_by_id
        ),
        "registry_only_program_rows": sum(
            r["resolution_link_method"] == "canonical_registry_only_no_candidate_event"
            for r in program_by_id.values()
        ),
        "title_metadata_only_program_candidates": sum(
            r["canonical_registry_match"] == "false" for r in program_by_id.values()
        ),
        "linked_event_rows": len(linked_rows),
        "unlinked_event_rows": len(linked) - len(linked_rows),
        "canonical_registry_linked_event_rows": len(registry_linked),
        "ambiguous_event_rows": len(ambiguous),
        "review_required_event_rows": len(review_required),
        "excluded_event_type_rows": len(excluded),
        "link_method_counts": dict(methods),
        "link_confidence_counts": dict(confidence),
        "event_type_counts": dict(event_types),
        "policy": (
            "Title-only resolution anchors are low-confidence and review-required. "
            "Only exact issuer-reviewed registry identity, resolution-date, completion, "
            "or unique period matches can use a canonical program ID. Heuristic links "
            "remain review-required. This is a candidate linkage dataset, not PDF-complete "
            "program verification and not a backtest-ready dataset."
        ),
        "data_handling": "Local-only. No network/API calls, PDF downloads, or external uploads."
    }

    out = Path(output_dir)
    out.mkdir(parents=True, exist_ok=True)
    write_csv(out / "program_event_link_candidates.csv", linked)
    write_csv(out / "program_candidate_master.csv", sorted(
        program_by_id.values(), key=lambda r: (r["company_code"], r["resolution_publication_datetime"], r["program_id"])
    ))
    (out / "program_linkage_summary.json").write_text(
        json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    return summary


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--events", required=True, help="Sequential PIT event CSV (local file)")
    ap.add_argument("--registry", required=True, help="Canonical source-reviewed program registry CSV")
    ap.add_argument("--output-dir", required=True, help="Local-only output directory")
    args = ap.parse_args()
    result = build(read_csv(args.events), read_csv(args.registry), args.output_dir)
    print(json.dumps(result, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
