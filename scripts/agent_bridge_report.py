#!/usr/bin/env python3
"""Agent Bridge Comm report framer (protocol 1.2.0-owner-context-build-order).

Produces the framed Markdown that queues REQUIRE (mirrors queue_audit.py rules):

    <!-- eb-report:<gh-report-id> -->\\n
    <compact JSON envelope>\\n
    \\n
    <report body (exact UTF-8 text whose digest is report_sha256)>

The report id is derived from the SHA-256 of the report body:
    gh-report-<sha256(body.encode("utf-8")).hexdigest()[:24]>

Issue labels MUST be exactly {"engineering-bridge", "eb-report"} (the tool does
not publish; publication stays with the authorised owner publisher).

Usage:
    python3 scripts/agent_bridge_report.py --body report.md \\
        --cycle FH-002 [--programme prg-93bbc3a82de3] [--version ...]
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys

PROGRAMME = "prg-93bbc3a82de3"
PROTOCOL_VERSION = "1.2.0-owner-context-build-order"
REQUIRED_LABELS = frozenset({"engineering-bridge", "eb-report"})
MARKER = re.compile(r"<!-- eb-(report|review):([A-Za-z0-9_-]{1,100}) -->\r?\n")
HEX64 = re.compile(r"^[0-9a-f]{64}$")
CYCLE = re.compile(r"^[A-Za-z0-9_-]{1,100}$")


def report_digest(body: str) -> str:
    """SHA-256 hex of the exact UTF-8 report body."""
    return hashlib.sha256(body.encode("utf-8")).hexdigest()


def report_id(body: str) -> str:
    """Digest-derived report identifier expected by queue_audit."""
    return "gh-report-" + report_digest(body)[:24]


def build_envelope(body: str, cycle_id: str, programme_id: str = PROGRAMME,
                   protocol_version: str = PROTOCOL_VERSION) -> dict:
    if not body.strip():
        raise ValueError("empty report body")
    if not CYCLE.fullmatch(cycle_id):
        raise ValueError("invalid cycle_id")
    return {
        "message_id": report_id(body),
        "programme_id": programme_id,
        "protocol_version": protocol_version,
        "cycle_id": cycle_id,
        "report_sha256": report_digest(body),
    }


def frame_report(body: str, cycle_id: str, programme_id: str = PROGRAMME,
                 protocol_version: str = PROTOCOL_VERSION) -> str:
    env = build_envelope(body, cycle_id, programme_id, protocol_version)
    meta = json.dumps(env, separators=(",", ":"), ensure_ascii=False)
    return "<!-- eb-report:%s -->\n%s\n\n%s" % (env["message_id"], meta, body)


def parse_report(issue_body: str, labels=None) -> dict:
    """Validate a framed report the way queue_audit does; return envelope + body."""
    if labels is not None:
        labels = set(labels)
        if labels & {"eb-report", "eb-review"} != {"eb-report"}:
            raise ValueError("ambiguous labels")
    m = MARKER.match(issue_body)
    if not m or m.group(1) != "report":
        raise ValueError("marker or kind")
    rest = issue_body[m.end():]
    parts = re.split(r"\r?\n\r?\n", rest, maxsplit=1)
    if len(parts) != 2:
        raise ValueError("envelope separator")
    metadata, report = parts
    env = json.loads(metadata)
    if not report.strip():
        raise ValueError("empty body")
    digest = report_digest(report)
    if env.get("report_sha256") != digest:
        raise ValueError("report digest")
    if env.get("message_id") != "gh-report-" + digest[:24]:
        raise ValueError("report id")
    if not HEX64.fullmatch(env["report_sha256"]):
        raise ValueError("invalid binding")
    if not CYCLE.fullmatch(env["cycle_id"]):
        raise ValueError("invalid binding")
    if env["message_id"] != m.group(2):
        raise ValueError("invalid binding")
    return {"envelope": env, "body": report}


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--body", required=True, help="UTF-8 report body file (hashed as-is)")
    ap.add_argument("--cycle", required=True)
    ap.add_argument("--programme", default=PROGRAMME)
    ap.add_argument("--version", default=PROTOCOL_VERSION)
    ap.add_argument("--out", help="write framed issue body here")
    args = ap.parse_args(argv)
    with open(args.body, "r", encoding="utf-8", newline="") as fh:
        body = fh.read()
    framed = frame_report(body, args.cycle, args.programme, args.version)
    parsed = parse_report(framed, REQUIRED_LABELS)
    if args.out:
        with open(args.out, "w", encoding="utf-8", newline="") as fh:
            fh.write(framed)
    print(json.dumps({"envelope": parsed["envelope"], "labels": sorted(REQUIRED_LABELS),
                      "bytes": len(framed.encode("utf-8")), "out": args.out}, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
