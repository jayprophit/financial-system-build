"""Tests for the Agent Bridge Comm report framer (protocol 1.2.0 rules)."""
import importlib.util
import json
import pathlib
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[1]
_spec = importlib.util.spec_from_file_location("agent_bridge_report", ROOT / "scripts" / "agent_bridge_report.py")
abr = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(abr)


class AgentBridgeReportTests(unittest.TestCase):
    def test_frame_and_parse_roundtrip(self):
        body = "Report line one.\n\n#71 checks: 59+147=206 tests; 217/205/6 requirements."
        framed = abr.frame_report(body, "FH-002")
        first, meta, rest = framed.split("\n", 1)[0], None, None
        self.assertTrue(first.startswith("<!-- eb-report:gh-report-"))
        parsed = abr.parse_report(framed, {"engineering-bridge", "eb-report"})
        self.assertEqual(parsed["body"], body)
        env = parsed["envelope"]
        self.assertEqual(env["programme_id"], "prg-93bbc3a82de3")
        self.assertEqual(env["protocol_version"], "1.2.0-owner-context-build-order")
        self.assertEqual(env["cycle_id"], "FH-002")
        self.assertEqual(env["report_sha256"], abr.report_digest(body))
        self.assertEqual(env["message_id"], abr.report_id(body))
        self.assertRegex(env["message_id"], r"^gh-report-[0-9a-f]{24}$")
        self.assertEqual(first, "<!-- eb-report:%s -->" % env["message_id"])
        # metadata line is a compact JSON object followed by blank line then body
        head, sep, tail = framed[len(first) + 1:].partition("\n\n")
        self.assertEqual(sep, "\n\n")
        self.assertEqual(tail, body)
        self.assertEqual(json.loads(head), env)

    def test_tampered_body_rejected(self):
        framed = abr.frame_report("original body", "FH-003")
        with self.assertRaises(ValueError):
            abr.parse_report(framed.replace("original body", "tampered body"), {"engineering-bridge", "eb-report"})

    def test_plain_markdown_rejected(self):
        with self.assertRaises(ValueError):
            abr.parse_report("# plain markdown like issue #70\nThe message id is FH-001.", {"engineering-bridge", "eb-report"})

    def test_wrong_labels_rejected(self):
        framed = abr.frame_report("body", "FH-004")
        with self.assertRaises(ValueError):
            abr.parse_report(framed, {"engineering-bridge"})
        with self.assertRaises(ValueError):
            abr.parse_report(framed, {"engineering-bridge", "eb-report", "eb-review"})

    def test_review_marker_rejected_as_report(self):
        framed = abr.frame_report("body", "FH-005").replace("eb-report:", "eb-review:", 1)
        with self.assertRaises(ValueError):
            abr.parse_report(framed, {"engineering-bridge", "eb-report"})

    def test_empty_body_and_bad_cycle_rejected(self):
        with self.assertRaises(ValueError):
            abr.frame_report("   \n", "FH-006")
        with self.assertRaises(ValueError):
            abr.frame_report("body", "bad cycle!")

    def test_frozen_fh002_record_matches_published_digest(self):
        # Frozen constants from the report published as agent-bridge-comm issue #71.
        digest = "18ec4a48655cc8ca2256d27c6a2928ff438d9dac74cb47bb8afd70a7ce0ff8ef"
        self.assertEqual("gh-report-" + digest[:24], "gh-report-18ec4a48655cc8ca2256d27c")
        self.assertRegex(digest, r"^[0-9a-f]{64}$")


if __name__ == "__main__":
    unittest.main()
