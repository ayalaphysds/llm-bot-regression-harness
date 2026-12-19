"""Unit, release-gate, Excel/HTML export, CLI, and Streamlit AppTest suite."""

from __future__ import annotations

import json
from pathlib import Path

from openpyxl import load_workbook
from streamlit.testing.v1 import AppTest

from regression_harness.bots import BaselineBotV1, CandidateBotV2
from regression_harness.cli import main as cli_main
from regression_harness.exporters import export_excel_report, export_html_report
from regression_harness.runner import compare_bot_versions, wilson_interval
from regression_harness.scenarios import build_scenarios


def test_scenarios_cover_12_bilingual_cases_with_10_variants_each() -> None:
    scenarios = build_scenarios()
    assert len(scenarios) == 12
    assert all(len(sc.variants) == 10 for sc in scenarios)
    languages = {sc.language for sc in scenarios}
    assert languages == {"en", "es"}
    channels = {sc.channel for sc in scenarios}
    assert channels == {"voice", "chat"}


def test_wilson_interval_bounds_are_valid() -> None:
    lo, hi = wilson_interval(10, 10)
    assert 0.70 < lo < hi <= 1.0
    lo_zero, hi_zero = wilson_interval(0, 10)
    assert lo_zero == 0.0
    assert 0.0 < hi_zero < 0.35


def test_clean_candidate_passes_go_release_gate() -> None:
    report = compare_bot_versions(
        BaselineBotV1(),
        CandidateBotV2(inject_regression=False),
        runs_per_scenario=10,
    )
    assert report.total_runs_per_bot == 120
    assert report.v1_overall_pass_rate < 0.65
    assert report.v2_overall_pass_rate == 1.0
    assert report.v2_p0_pass_rate == 1.0
    assert report.release_verdict == "GO"
    assert len(report.defect_tickets) == 0
    assert len(report.regressed_scenarios) == 0


def test_injected_regression_triggers_nogo_gate_and_tickets() -> None:
    report = compare_bot_versions(
        BaselineBotV1(),
        CandidateBotV2(inject_regression=True),
        runs_per_scenario=10,
    )
    assert report.release_verdict == "NO-GO"
    assert "SC-03" in report.failed_p0_scenarios
    assert "SC-09" in report.failed_p0_scenarios
    assert len(report.defect_tickets) >= 6


def test_excel_and_html_exports_contain_expected_structure(tmp_path: Path) -> None:
    report = compare_bot_versions(
        BaselineBotV1(),
        CandidateBotV2(inject_regression=False),
        runs_per_scenario=10,
    )
    xlsx_path = export_excel_report(report, tmp_path / "regression.xlsx")
    html_path = export_html_report(report, tmp_path / "regression.html")

    assert xlsx_path.exists()
    wb = load_workbook(xlsx_path, data_only=False)
    assert wb.sheetnames == [
        "Release_Gate_Summary",
        "Scenario_Comparison_10x",
        "Run_Level_Logs",
        "Reproducible_Defects",
    ]
    ws_sum = wb["Release_Gate_Summary"]
    assert str(ws_sum["B5"].value).startswith("=IF(")
    assert str(ws_sum["B6"].value).startswith("=COUNTA(")
    assert str(ws_sum["B8"].value).startswith("=AVERAGE(")
    assert wb["Run_Level_Logs"].max_row == 121

    html_text = html_path.read_text(encoding="utf-8")
    assert "GATE VERDICT: GO" in html_text
    assert "SC-01" in html_text and "SC-12" in html_text


def test_cli_returns_zero_for_go_and_two_for_nogo(tmp_path: Path) -> None:
    go_dir = tmp_path / "go"
    code_go = cli_main(["--runs", "10", "--out-dir", str(go_dir)])
    assert code_go == 0
    summary = json.loads((go_dir / "regression_summary.json").read_text(encoding="utf-8"))
    assert summary["release_verdict"] == "GO"
    assert summary["total_runs_per_bot"] == 120

    nogo_dir = tmp_path / "nogo"
    code_nogo = cli_main(["--runs", "10", "--out-dir", str(nogo_dir), "--inject-regression"])
    assert code_nogo == 2
    nogo_summary = json.loads((nogo_dir / "regression_summary.json").read_text(encoding="utf-8"))
    assert nogo_summary["release_verdict"] == "NO-GO"
    assert nogo_summary["defect_tickets_count"] >= 6


def test_streamlit_app_renders_both_go_and_nogo_modes() -> None:
    app_file = Path(__file__).resolve().parents[1] / "app.py"
    at = AppTest.from_file(str(app_file))
    at.run(timeout=20)
    assert not at.exception
    assert len(at.success) >= 1

    # Toggle simulated regression and verify NO-GO banner renders cleanly
    at.toggle[0].set_value(True).run(timeout=20)
    assert not at.exception
    assert len(at.error) >= 1
