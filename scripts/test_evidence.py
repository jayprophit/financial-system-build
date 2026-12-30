#!/usr/bin/env python3
"""WP-AUDIT-04: structured executed-test evidence collection and binding.

Runs the repository unittest suites in-process, records every executed test id
with its outcome and duration, and binds executed tests to requirements using
the (unverified) lexical candidates from traceability-map.json. Bindings remain
"lexical_candidate_unverified" - executing a candidate test is NOT acceptance.

Usage:
    python3 scripts/test_evidence.py --out knowledge/financial-system/test-evidence.json \
        [--commit SHA] [--suite tests] [--suite tests_app]

Notes:
  * Skipped, failed, errored tests are preserved (never dropped).
  * This artifact is an execution snapshot (timestamps/durations vary per run);
    only the pure summary/binding functions and structural invariants are
    unit-tested deterministically.
"""
from __future__ import annotations

import argparse
import hashlib
import io
import json
import os
import platform
import sys
import time
import unittest
from datetime import datetime, timezone

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TRACE = os.path.join(ROOT, "knowledge", "financial-system", "traceability-map.json")


class _Result(unittest.TextTestResult):
    def __init__(self, *a, **k):
        super().__init__(*a, **k)
        self.outcomes = {}
        self._t0 = {}

    def startTest(self, test):
        self._t0[test.id()] = time.monotonic()
        super().startTest(test)

    def _dur(self, test):
        return round(time.monotonic() - self._t0.get(test.id(), time.monotonic()), 4)

    def addSuccess(self, test):
        super().addSuccess(test)
        self.outcomes[test.id()] = {"status": "passed", "duration_s": self._dur(test)}

    def addFailure(self, test, err):
        super().addFailure(test, err)
        self.outcomes[test.id()] = {"status": "failed", "duration_s": self._dur(test),
                                    "detail_sha256": _err_hash(self, err)}

    def addError(self, test, err):
        super().addError(test, err)
        self.outcomes[test.id()] = {"status": "error", "duration_s": self._dur(test),
                                    "detail_sha256": _err_hash(self, err)}

    def addSkip(self, test, reason):
        super().addSkip(test, reason)
        self.outcomes[test.id()] = {"status": "skipped", "duration_s": self._dur(test),
                                    "detail_sha256": hashlib.sha256(str(reason).encode()).hexdigest()}

    def addExpectedFailure(self, test, err):
        super().addExpectedFailure(test, err)
        self.outcomes[test.id()] = {"status": "expected_failure", "duration_s": self._dur(test)}

    def addUnexpectedSuccess(self, test):
        super().addUnexpectedSuccess(test)
        self.outcomes[test.id()] = {"status": "unexpected_success", "duration_s": self._dur(test)}


def compute_tree_digest() -> str:
    """Deterministic digest of the executed Python source tree (paths + contents)."""
    h = hashlib.sha256()
    for base in ("financial_system", "scripts", "tests", "tests_app"):
        directory = os.path.join(ROOT, base)
        if not os.path.isdir(directory):
            continue
        for fn in sorted(os.listdir(directory)):
            if not fn.endswith(".py"):
                continue
            path = os.path.join(directory, fn)
            h.update((base + "/" + fn).encode("utf-8"))
            with open(path, "rb") as fh:
                h.update(hashlib.sha256(fh.read()).digest())
    return h.hexdigest()


def _err_hash(result, err) -> str:
    try:
        text = result._exc_info_to_string(err, None)
    except Exception:
        text = repr(err)
    return hashlib.sha256(text.encode("utf-8", "replace")).hexdigest()


def run_suites(suites) -> dict:
    outcomes = {}
    streams = []
    prev = os.environ.get("FS_EVIDENCE_CAPTURE")
    os.environ["FS_EVIDENCE_CAPTURE"] = "1"
    try:
        for sdir in suites:
            path = os.path.join(ROOT, sdir)
            loader = unittest.TestLoader()
            suite = loader.discover(path, top_level_dir=path)
            buf = io.StringIO()
            runner = unittest.TextTestRunner(stream=buf, verbosity=0, resultclass=_Result)
            res = runner.run(suite)
            for tid, row in res.outcomes.items():
                if tid in outcomes:
                    # preserve duplicates rather than silently overwriting
                    outcomes[tid + "#dup"] = row
                else:
                    outcomes[tid] = row
            streams.append(buf.getvalue())
    finally:
        if prev is None:
            os.environ.pop("FS_EVIDENCE_CAPTURE", None)
        else:
            os.environ["FS_EVIDENCE_CAPTURE"] = prev
    return {"outcomes": outcomes, "log_tail_sha256": hashlib.sha256("".join(streams).encode()).hexdigest()}


def summarise(outcomes: dict) -> dict:
    counts = {}
    for row in outcomes.values():
        counts[row["status"]] = counts.get(row["status"], 0) + 1
    return {
        "tests_executed": len(outcomes),
        "passed": counts.get("passed", 0),
        "failed": counts.get("failed", 0),
        "errors": counts.get("error", 0),
        "skipped": counts.get("skipped", 0),
        "expected_failure": counts.get("expected_failure", 0),
        "unexpected_success": counts.get("unexpected_success", 0),
    }


def bind_to_requirements(outcomes: dict, trace_map: dict) -> list:
    """Bind executed tests to requirements via unverified lexical candidates."""
    executed_ids = {tid: row for tid, row in outcomes.items() if not tid.endswith("#dup")}
    bindings = []
    for rec in trace_map.get("records", []):
        for cand in rec.get("candidate_tests", []):
            tid = cand["test_id"]
            if tid in executed_ids:
                bindings.append({
                    "requirement_id": rec["id"],
                    "classification": rec["classification"],
                    "test_id": tid,
                    "score": cand["score"],
                    "result": executed_ids[tid]["status"],
                    "basis": "lexical_candidate_unverified",
                })
    bindings.sort(key=lambda b: (b["requirement_id"], b["test_id"]))
    return bindings


def build_evidence(outcomes: dict, trace_map: dict, commit: str = "", suites=None) -> dict:
    bindings = bind_to_requirements(outcomes, trace_map)
    passed_tests = {tid for tid, row in outcomes.items() if row["status"] == "passed"}
    reqs_with_passed_candidate = sorted({b["requirement_id"] for b in bindings if b["result"] == "passed"})
    source_req_ids = {r["id"] for r in trace_map.get("records", []) if r["classification"] == "source_defined"}
    source_bound = [rid for rid in reqs_with_passed_candidate if rid in source_req_ids]
    return {
        "schema": "financial-system.test-evidence/v1",
        "candidate_commit": commit or None,
        "source_tree_sha256": compute_tree_digest(),
        "generated_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "environment": {"python": platform.python_version(), "platform": sys.platform,
                        "suites": suites or [],
                        "ignored_env": ["FS_EVIDENCE_CAPTURE"],
                        "justified_exclusions": [
                            "test_evidence.TestEvidenceArtifactTests.* skipped during their own capture run "
                            "so the snapshot cannot depend on itself"]},
        "summary": summarise(outcomes),
        "tests": {tid: outcomes[tid] for tid in sorted(outcomes)},
        "requirement_test_bindings": bindings,
        "binding_summary": {
            "basis": "lexical_candidate_unverified",
            "bindings_total": len(bindings),
            "bindings_to_passed_tests": sum(1 for b in bindings if b["result"] == "passed"),
            "source_defined_with_passed_candidate_test": len(source_bound),
            "source_defined_total": len(source_req_ids),
            "independently_accepted": 0,
            "note": "passing candidate tests are not requirement acceptance",
        },
    }


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--out", default=os.path.join(ROOT, "knowledge", "financial-system", "test-evidence.json"))
    ap.add_argument("--commit", default=os.environ.get("GITHUB_SHA", ""))
    ap.add_argument("--suite", action="append", dest="suites")
    ap.add_argument("--exit-fast", action="store_true",
                    help="flush output and os._exit after writing (avoids lingering non-daemon test threads)")
    args = ap.parse_args(argv)
    suites = args.suites or ["tests", "tests_app"]
    run = run_suites(suites)
    with open(TRACE, encoding="utf-8") as fh:
        trace_map = json.load(fh)
    ev = build_evidence(run["outcomes"], trace_map, args.commit, suites)
    ev["log_tail_sha256"] = run["log_tail_sha256"]
    ev["termination"] = {"mode": "os._exit" if args.exit_fast else "normal",
                          "normal_shutdown": not args.exit_fast}
    with open(args.out, "w", encoding="utf-8") as fh:
        json.dump(ev, fh, indent=1, ensure_ascii=False, sort_keys=True)
        fh.write("\n")
    print(json.dumps({"summary": ev["summary"], "binding_summary": ev["binding_summary"]}))
    rc = 0 if ev["summary"]["failed"] == 0 and ev["summary"]["errors"] == 0 else 1
    if args.exit_fast:
        sys.stdout.flush()
        sys.stderr.flush()
        os._exit(rc)
    return rc


if __name__ == "__main__":
    raise SystemExit(main())
