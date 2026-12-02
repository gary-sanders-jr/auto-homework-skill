"""Run the real scan/plan/collect functions with a fixed clock and fixture transport."""

import argparse
import contextlib
import datetime as dt
import io
import json
import socket
from pathlib import Path
from unittest.mock import patch

from demo.fixture_canvas import FixtureCanvas
from scripts import canvas_helper as helper


class DemoClock(dt.datetime):
    @classmethod
    def now(cls, tz=None):
        value = cls(2030, 1, 1, 12, tzinfo=dt.timezone.utc)
        return value.astimezone(tz) if tz else value.replace(tzinfo=None)


def run_demo(out):
    out = Path(out)
    out.mkdir(parents=True, exist_ok=False)
    client = FixtureCanvas()
    with patch.object(helper.dt, "datetime", DemoClock), \
            patch.object(helper, "CanvasClient", return_value=client), \
            patch.object(socket.socket, "connect", side_effect=AssertionError("Demo network is disabled")), \
            patch.object(socket, "create_connection", side_effect=AssertionError("Demo network is disabled")):
        rows = helper.due_soon_rows(client, days=30)
        scan = helper.due_soon_payload(rows, days=30)
        helper.write_json(str(out / "scan.json"), scan)
        plan = helper.make_work_plan(rows, days=30)
        # Scripted example choice, not an LLM decision or real user approval.
        plan["assignments"][0]["owner"] = "skill"
        helper.write_json(str(out / "plan.json"), plan)
        helper.write_text(str(out / "plan.md"), helper.work_plan_markdown(plan))
        args = helper.build_parser().parse_args([
            "collect-selected", "--plan", str(out / "plan.json"), "--out-dir", str(out / "work"),
        ])
        with contextlib.redirect_stdout(io.StringIO()) as captured:
            args.func(args)
        collected = json.loads(captured.getvalue())
        helper.write_json(str(out / "collection.json"), collected)
        args = helper.build_parser().parse_args([
            "submit-text", "--course-id", "101", "--assignment-id", "201", "--body", "Synthetic draft",
        ])
        try:
            args.func(args)
        except SystemExit as exc:
            refusal = str(exc)
        else:
            raise AssertionError("Submission guard failed")
        summary = {
            "mode": "offline-fixture", "clock": "2030-01-01T12:00:00Z",
            "assignment_count": scan["count"], "submitted": scan["submitted_count"],
            "unsubmitted": scan["unsubmitted_count"], "unknown": scan["unknown_submission_count"],
            "collected": collected["collected_count"], "submission_refused": refusal,
            "write_requests": sum(t["method"] != "GET" for t in client.trace),
        }
        helper.write_json(str(out / "summary.json"), summary)
        helper.write_json(str(out / "trace.json"), client.trace)
    return summary


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", default="demo-output", help="New output directory; existing directories are not overwritten.")
    args = parser.parse_args()
    try:
        summary = run_demo(args.out)
    except FileExistsError:
        parser.error("Output directory already exists. Choose a new --out path.")
    print("OFFLINE DEMO | synthetic Canvas data | fixed clock: " + summary["clock"])
    print(f"Scan: {summary['assignment_count']} assignments; {summary['unsubmitted']} unsubmitted; "
          f"{summary['submitted']} submitted; {summary['unknown']} unknown")
    print(f"Collect: {summary['collected']} selected work package with sample.csv and draft template")
    print("Submission: BLOCKED without --confirm-submit")
    print(f"Write requests: {summary['write_requests']} | Model calls: 0 | Real Canvas requests: 0")
    print("Inspect: scan.json, plan.md, work/, summary.json, trace.json in " + args.out)


if __name__ == "__main__":
    main()
