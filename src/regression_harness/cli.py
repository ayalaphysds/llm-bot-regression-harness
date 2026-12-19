"""Command-line entry point for CI/CD Go/No-Go conversational regression gating."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from .bots import BaselineBotV1, CandidateBotV2
from .exporters import export_excel_report, export_html_report
from .runner import compare_bot_versions


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description=(
            "Run pass@10 conversational AI regression testing between Baseline V1 and "
            "Candidate V2, returning exit code 0 (GO) or 2 (NO-GO)."
        )
    )
    parser.add_argument(
        "--runs",
        type=int,
        default=10,
        help="Independent phrasing/stress runs per scenario (default: 10).",
    )
    parser.add_argument(
        "--out-dir",
        type=Path,
        default=Path("reports"),
        help="Output directory for Excel (.xlsx), HTML, and JSON summary.",
    )
    parser.add_argument(
        "--inject-regression",
        action="store_true",
        help="Inject deterministic regressions into Candidate V2 to verify NO-GO gating.",
    )
    args = parser.parse_args(argv)

    baseline = BaselineBotV1()
    candidate = CandidateBotV2(inject_regression=args.inject_regression)
    report = compare_bot_versions(
        baseline_bot=baseline,
        candidate_bot=candidate,
        runs_per_scenario=args.runs,
    )

    args.out_dir.mkdir(parents=True, exist_ok=True)
    xlsx_path = export_excel_report(report, args.out_dir / "pre_release_regression_report.xlsx")
    html_path = export_html_report(report, args.out_dir / "pre_release_regression_report.html")
    json_path = args.out_dir / "regression_summary.json"
    json_path.write_text(
        json.dumps(report.to_summary_dict(), indent=2, ensure_ascii=False),
        encoding="utf-8",
    )

    print(
        f"[{report.release_verdict}] {report.baseline_version} ({report.v1_overall_pass_rate:.1%})"
        f" -> {report.candidate_version} ({report.v2_overall_pass_rate:.1%}) "
        f"| Delta: {report.overall_delta_pp:+.1f} pp | P0: {report.v2_p0_pass_rate:.1%}"
    )
    print(f"Reports saved: {xlsx_path}, {html_path}, {json_path}")
    return 0 if report.release_verdict == "GO" else 2


if __name__ == "__main__":
    sys.exit(main())
