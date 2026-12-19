#!/usr/bin/env python3
"""Audit the existing company-program-disclosure event joins without mutating inputs."""
import argparse
import csv
import json
import re
from collections import Counter, defaultdict
from datetime import date, datetime
from pathlib import Path


def read_csv(path):
    with Path(path).open(encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


def normalize_code(value):
    code = (value or "").strip().upper()
    if re.fullmatch(r"\d{4}", code):
        return code + "0"
    return code


def parse_date(value):
    value = (value or "").strip()
    if not value:
        return None
    try:
        return date.fromisoformat(value[:10])
    except ValueError:
        try:
            return datetime.fromisoformat(value.replace("Z", "+00:00")).date()
        except ValueError:
            return None


def truthy(value):
    return str(value or "").strip().lower() in {"true", "1", "yes"}


def audit(master_rows, event_rows, monthly_rows):
    master_by_id = {}
    master_by_code = defaultdict(list)
    master_by_alias = {}
    for row in master_rows:
        pid = (row.get("program_id") or "").strip()
        if not pid:
            raise ValueError("program master contains blank program_id")
        if pid in master_by_id:
            raise ValueError(f"duplicate program_id in master: {pid}")
        master_by_id[pid] = row
        master_by_code[normalize_code(row.get("company_code"))].append(row)
        # The Drive master uses a canonical program_id, while some source
        # ledgers retain a detail-registry ID. Resolve only explicit aliases
        # or the shared issuer+resolution-date key; never infer from company
        # code alone.
        for field in ("detail_registry_program_id", "canonical_key", "canonical_program_key"):
            alias = (row.get(field) or "").strip()
            if not alias or alias == pid:
                continue
            previous = master_by_alias.get(alias)
            if previous and previous.get("program_id") != pid:
                raise ValueError(f"ambiguous program alias {alias}: {previous.get('program_id')} vs {pid}")
            master_by_alias[alias] = row

    event_ids = set()
    event_by_id = {}
    link_audit = []
    for row in event_rows:
        eid = (row.get("id") or row.get("disclosure_id") or "").strip()
        if not eid:
            raise ValueError("event ledger contains blank disclosure ID")
        if eid in event_ids:
            raise ValueError(f"duplicate disclosure ID in event ledger: {eid}")
        event_ids.add(eid)
        event_by_id[eid] = row

        pid = (row.get("canonical_program_id") or "").strip()
        code = normalize_code(row.get("company_code"))
        published = parse_date(row.get("publication_datetime"))
        declared_link_state = (row.get("program_link_state_v3") or "").strip()
        if pid:
            program = master_by_id.get(pid)
            if not program:
                link_audit.append({
                    "disclosure_id": eid, "canonical_program_id": pid,
                    "company_code_normalized": code, "link_audit_status": "HOLD_MISSING_PROGRAM",
                    "declared_link_state": declared_link_state,
                    "unlinked_reason": "", "company_code_matches": "false",
                    "link_state_matches": "false",
                    "published_on_or_after_resolution": "false",
                    "final_actuals_future_to_event": "",
                })
                continue
            program_code = normalize_code(program.get("company_code"))
            resolution = parse_date(program.get("resolution_date"))
            code_match = bool(code and program_code and code == program_code)
            after_resolution = bool(published and resolution and published >= resolution)
            actual_asof = parse_date(program.get("actual_asof"))
            future_final = bool(published and actual_asof and actual_asof > published)
            link_state_match = declared_link_state in {"DOCUMENTED_EXACT", "DOCUMENTED_LINK", "EXACT"}
            status = "LINKED_VALIDATED" if code_match and after_resolution and link_state_match else "HOLD_LINK_INTEGRITY"
            link_audit.append({
                "disclosure_id": eid, "canonical_program_id": pid,
                "company_code_normalized": code, "link_audit_status": status,
                "declared_link_state": declared_link_state,
                "unlinked_reason": "", "company_code_matches": str(code_match).lower(),
                "link_state_matches": str(link_state_match).lower(),
                "published_on_or_after_resolution": str(after_resolution).lower(),
                "final_actuals_future_to_event": str(future_final).lower(),
                "program_actual_asof": program.get("actual_asof", ""),
                "event_publication_date": published.isoformat() if published else "",
                "program_resolution_date": program.get("resolution_date", ""),
            })
        else:
            issuer_programs = master_by_code.get(code, [])
            candidates = []
            for program in issuer_programs:
                resolution = parse_date(program.get("resolution_date"))
                start = parse_date(program.get("period_start"))
                end = parse_date(program.get("period_end"))
                if published and resolution and published >= resolution:
                    if (not start or published >= start) and (not end or published <= end):
                        candidates.append(program)
            reason = (
                "same_issuer_and_period_requires_documentary_link"
                if candidates else
                "same_issuer_but_no_matching_program_period"
                if issuer_programs else
                "no_program_master_for_issuer"
            )
            unlinked_state_match = declared_link_state in {"UNLINKED_NO_PROGRAM", "UNLINKED"}
            status = "UNLINKED_RETAINED" if unlinked_state_match else "HOLD_LINK_STATE_MISMATCH"
            link_audit.append({
                "disclosure_id": eid, "canonical_program_id": "",
                "company_code_normalized": code, "link_audit_status": status,
                "declared_link_state": declared_link_state,
                "unlinked_reason": reason, "company_code_matches": "",
                "link_state_matches": str(unlinked_state_match).lower(),
                "published_on_or_after_resolution": "",
                "final_actuals_future_to_event": "",
                "candidate_program_ids": ";".join(p.get("program_id", "") for p in candidates),
                "event_publication_date": published.isoformat() if published else "",
            })

    monthly_audit = []
    monthly_ids = set()
    monthly_rows_by_program = defaultdict(list)
    for row in monthly_rows:
        pid = (row.get("program_id") or "").strip()
        canonical_key = (row.get("canonical_program_key") or "").strip()
        sid = (row.get("source_disclosure_id") or "").strip()
        if sid in monthly_ids:
            raise ValueError(f"duplicate monthly source_disclosure_id: {sid}")
        monthly_ids.add(sid)
        # Resolve a source-ledger ID through an explicit registry alias or
        # canonical issuer+resolution key. Preserve the source ID in output.
        program = (master_by_id.get(pid) or master_by_alias.get(pid)
                   or master_by_alias.get(canonical_key))
        resolved_pid = (program.get("program_id") or "").strip() if program else ""
        event = event_by_id.get(sid)
        code_match = bool(program and normalize_code(row.get("company_code")) ==
                          normalize_code(program.get("company_code")))
        event_link_match = bool(event and event.get("canonical_program_id") == resolved_pid)
        if not program:
            status = "HOLD_MISSING_PROGRAM"
        elif event and not event_link_match:
            status = "HOLD_EVENT_PROGRAM_MISMATCH"
        elif not code_match:
            status = "HOLD_COMPANY_CODE_MISMATCH"
        elif not event:
            status = "SOURCE_EVENT_NOT_IN_31_ROW_SAMPLE"
        else:
            status = "MONTHLY_LINK_VALIDATED"
        if program:
            monthly_rows_by_program[resolved_pid].append(row)
        monthly_audit.append({
            "program_id_input": pid,
            "canonical_program_id": resolved_pid,
            "program_alias_resolved": str(bool(program and pid != resolved_pid)).lower(),
            "canonical_program_key": canonical_key,
            "source_disclosure_id": sid,
            "reporting_period": row.get("reporting_period", ""),
            "source_event_exists_in_sample": str(bool(event)).lower(),
            "source_event_program_matches": str(event_link_match).lower(),
            "company_code_matches": str(code_match).lower(),
            "source_reconciliation_required": str(truthy(row.get("source_reconciliation_required"))).lower(),
            "continuity_status_v3": row.get("continuity_status_v3", ""),
            "monthly_link_audit_status": status,
            "source_event_publication_datetime": event.get("publication_datetime", "") if event else "",
        })

    program_summary = []
    for pid, program in sorted(master_by_id.items()):
        linked = [r for r in event_rows if (r.get("canonical_program_id") or "").strip() == pid]
        months = monthly_rows_by_program.get(pid, [])
        program_summary.append({
            "program_id": pid,
            "company_code": program.get("company_code", ""),
            "company_name": program.get("company_name", ""),
            "resolution_date": program.get("resolution_date", ""),
            "linked_event_rows": len(linked),
            "monthly_rows": len(months),
            "monthly_source_hold_rows": sum(truthy(r.get("source_reconciliation_required")) for r in months),
            "pitr_ready": program.get("pitr_ready", ""),
            "price_join_ready": program.get("price_join_ready", ""),
            "backtest_allowed": program.get("backtest_allowed", ""),
        })

    link_counts = Counter(r["link_audit_status"] for r in link_audit)
    unlinked_reasons = Counter(r.get("unlinked_reason", "") for r in link_audit if r["link_audit_status"] == "UNLINKED_RETAINED")
    monthly_counts = Counter(r["monthly_link_audit_status"] for r in monthly_audit)
    summary = {
        "schema_version": "1.0",
        "program_master_rows": len(master_rows),
        "unique_program_ids": len(master_by_id),
        "disclosure_event_rows": len(event_rows),
        "unique_disclosure_ids": len(event_ids),
        # Keep declared links separate from links that passed master/code/date QA.
        "linked_event_rows": sum(bool((r.get("canonical_program_id") or "").strip()) for r in event_rows),
        "validated_linked_event_rows": sum(r["link_audit_status"] == "LINKED_VALIDATED" for r in link_audit),
        "unlinked_event_rows": sum(not bool((r.get("canonical_program_id") or "").strip()) for r in event_rows),
        "linked_unique_programs": len({r["canonical_program_id"] for r in link_audit
                                       if r["link_audit_status"] == "LINKED_VALIDATED"}),
        "declared_linked_unique_programs": len({(r.get("canonical_program_id") or "").strip()
                                                for r in event_rows
                                                if (r.get("canonical_program_id") or "").strip()}),
        "link_audit_status_counts": dict(link_counts),
        "unlinked_reason_counts": dict(unlinked_reasons),
        "monthly_rows": len(monthly_rows),
        "monthly_link_audit_status_counts": dict(monthly_counts),
        "monthly_source_reconciliation_rows": sum(truthy(r.get("source_reconciliation_required")) for r in monthly_rows),
        "programs_backtest_allowed": sum(truthy(r.get("backtest_allowed")) for r in master_rows),
        "policy": "Company-code match alone never creates a program link. Unlinked events are retained with explicit reasons. Final master actuals published after an event are flagged as future information.",
    }
    return link_audit, monthly_audit, program_summary, summary


def write_csv(path, rows):
    if not rows:
        Path(path).write_text("", encoding="utf-8")
        return
    with Path(path).open("w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(dict.fromkeys(k for r in rows for k in r)))
        w.writeheader()
        w.writerows(rows)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--program-master", required=True)
    ap.add_argument("--event-ledger", required=True)
    ap.add_argument("--monthly-ledger", required=True)
    ap.add_argument("--output-dir", required=True)
    args = ap.parse_args()
    links, monthly, programs, summary = audit(
        read_csv(args.program_master), read_csv(args.event_ledger), read_csv(args.monthly_ledger))
    out = Path(args.output_dir)
    out.mkdir(parents=True, exist_ok=True)
    write_csv(out / "program_event_link_audit.csv", links)
    write_csv(out / "monthly_source_link_audit.csv", monthly)
    write_csv(out / "program_integration_summary.csv", programs)
    (out / "integrity_summary.json").write_text(
        json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(summary, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
