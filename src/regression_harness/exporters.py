"""Styled 4-tab Excel (.xlsx) workbook and standalone HTML release-gate report."""

from __future__ import annotations

from html import escape
from io import BytesIO
from pathlib import Path

from openpyxl import Workbook
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter

from .runner import ComparisonReport

NAVY_FILL = PatternFill("solid", fgColor="1B365D")
SUBHEADER_FILL = PatternFill("solid", fgColor="EDF2F7")
GO_FILL = PatternFill("solid", fgColor="DEF7EC")
NOGO_FILL = PatternFill("solid", fgColor="FDE8E8")
WARN_FILL = PatternFill("solid", fgColor="FEF3C7")

HEADER_FONT = Font(name="Calibri", size=11, bold=True, color="FFFFFF")
TITLE_FONT = Font(name="Calibri", size=14, bold=True, color="1B365D")
BOLD_FONT = Font(name="Calibri", size=10, bold=True, color="1F2937")
BODY_FONT = Font(name="Calibri", size=10, color="1F2937")
GO_FONT = Font(name="Calibri", size=11, bold=True, color="03543F")
NOGO_FONT = Font(name="Calibri", size=11, bold=True, color="9B1C1C")

THIN_BORDER = Border(
    left=Side(style="thin", color="D1D5DB"),
    right=Side(style="thin", color="D1D5DB"),
    top=Side(style="thin", color="D1D5DB"),
    bottom=Side(style="thin", color="D1D5DB"),
)


def _style_header(ws, row_idx: int, col_count: int) -> None:
    for c in range(1, col_count + 1):
        cell = ws.cell(row=row_idx, column=c)
        cell.fill = NAVY_FILL
        cell.font = HEADER_FONT
        cell.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
        cell.border = THIN_BORDER
    ws.row_dimensions[row_idx].height = 24


def _autofit(ws, max_width: int = 44) -> None:
    for col in ws.columns:
        letter = get_column_letter(col[0].column)
        best = 10
        for cell in col:
            if cell.value is not None:
                val = str(cell.value)
                if val.startswith("="):
                    best = max(best, 14)
                else:
                    best = max(best, min(max_width, len(val) + 3))
        ws.column_dimensions[letter].width = best


def build_excel_workbook(report: ComparisonReport) -> Workbook:
    """Build a 4-sheet pre-release regression Excel workbook with live formulas."""
    wb = Workbook()

    # --- Sheet 1: Release_Gate_Summary ---
    ws_sum = wb.active
    ws_sum.title = "Release_Gate_Summary"
    ws_sum["A1"] = "Pre-Release Conversational AI Regression Gate Report"
    ws_sum["A1"].font = TITLE_FONT
    ws_sum["A2"] = (
        f"Baseline: {report.baseline_version}  |  "
        f"Candidate: {report.candidate_version}  |  "
        f"Generated: {report.generated_at_utc}"
    )
    ws_sum["A2"].font = Font(name="Calibri", size=10, italic=True, color="4B5563")

    last_sc_row = 1 + len(report.scenario_comparisons)
    last_log_row = 1 + len(report.candidate_runs)
    last_tkt_row = max(2, 1 + len(report.defect_tickets))

    headers = ["Release Gate Metric", "Value", "Notes"]
    for c, h in enumerate(headers, 1):
        ws_sum.cell(row=4, column=c, value=h)
    _style_header(ws_sum, 4, 3)

    kpi_rows = [
        (
            "Release Gate Verdict",
            (
                f'=IF(AND(COUNTIF(Scenario_Comparison_10x!M2:M{last_sc_row},"REGRESSED")=0,'
                f'COUNTIF(Scenario_Comparison_10x!M2:M{last_sc_row},"BLOCK_P0")=0,'
                f"AVERAGE(Scenario_Comparison_10x!I2:I{last_sc_row})>=0.95),\"GO\",\"NO-GO\")"
            ),
            "Live formula: 0 regressions, 0 P0 failures, overall pass@N >= 95%",
            None,
        ),
        (
            "Scenarios Tested",
            f"=COUNTA(Scenario_Comparison_10x!A2:A{last_sc_row})",
            f"{report.runs_per_scenario} independent phrasing runs per scenario",
            "0",
        ),
        (
            "Total Runs per Bot Version",
            f"=SUM(Scenario_Comparison_10x!E2:E{last_sc_row})",
            "Synthetic EN/ES voice & chat stress suite",
            "0",
        ),
        (
            "Baseline (V1) Overall Pass Rate",
            f"=AVERAGE(Scenario_Comparison_10x!G2:G{last_sc_row})",
            report.baseline_version,
            "0.0%",
        ),
        (
            "Candidate (V2) Overall Pass Rate",
            f"=AVERAGE(Scenario_Comparison_10x!I2:I{last_sc_row})",
            report.candidate_version,
            "0.0%",
        ),
        (
            "Net Improvement (Candidate - Baseline)",
            "=B9-B8",
            "Percentage-point lift across all runs",
            "+0.0%;-0.0%;0.0%",
        ),
        (
            "Candidate P0-Critical Pass Rate",
            report.v2_p0_pass_rate,
            "Must equal 100.0% for GO decision",
            "0.0%",
        ),
        (
            "Candidate p95 Latency (ms)",
            report.v2_p95_latency_ms,
            f"Baseline p95 was {report.v1_p95_latency_ms} ms",
            "0",
        ),
        (
            "Regressed Scenarios",
            f'=COUNTIF(Scenario_Comparison_10x!M2:M{last_sc_row},"REGRESSED")',
            "Candidate pass rate strictly below Baseline",
            "0",
        ),
        (
            "Candidate Run Failures Logged",
            f'=COUNTIF(Run_Level_Logs!I2:I{last_log_row},"FAIL")',
            "Individual phrasing runs failing policy assertions",
            "0",
        ),
        (
            "Reproducible Defect Tickets",
            f"=IF(Reproducible_Defects!A2=\"NONE\",0,COUNTA(Reproducible_Defects!A2:A{last_tkt_row}))",
            "Actionable tickets for Engineering / Conversational Design",
            "0",
        ),
    ]

    for idx, (label, val, note, num_fmt) in enumerate(kpi_rows, start=5):
        c1 = ws_sum.cell(row=idx, column=1, value=label)
        c2 = ws_sum.cell(row=idx, column=2, value=val)
        c3 = ws_sum.cell(row=idx, column=3, value=note)
        c1.font = BOLD_FONT
        c2.font = GO_FONT if (idx == 5 and report.release_verdict == "GO") else (
            NOGO_FONT if idx == 5 else BODY_FONT
        )
        c3.font = BODY_FONT
        if idx == 5:
            c2.fill = GO_FILL if report.release_verdict == "GO" else NOGO_FILL
        if num_fmt:
            c2.number_format = num_fmt
        for cell in (c1, c2, c3):
            cell.border = THIN_BORDER
            cell.alignment = Alignment(vertical="center")
    ws_sum.freeze_panes = "A5"

    # --- Sheet 2: Scenario_Comparison_10x ---
    ws_cmp = wb.create_sheet("Scenario_Comparison_10x")
    cmp_headers = [
        "Scenario ID",
        "Scenario Name",
        "Lang",
        "Channel",
        "Runs",
        "Severity",
        "V1 Pass Rate",
        "V1 95% CI",
        "V2 Pass Rate",
        "V2 95% CI",
        "Delta (pp)",
        "V2 p95 (ms)",
        "Gate Status",
    ]
    for c, h in enumerate(cmp_headers, 1):
        ws_cmp.cell(row=1, column=c, value=h)
    _style_header(ws_cmp, 1, len(cmp_headers))

    for row_idx, sc in enumerate(report.scenario_comparisons, start=2):
        vals = [
            sc.scenario_id,
            sc.scenario_name,
            sc.language.upper(),
            sc.channel.title(),
            sc.runs_per_bot,
            sc.severity,
            sc.v1_pass_rate,
            f"[{sc.v1_ci_low:.0%}, {sc.v1_ci_high:.0%}]",
            sc.v2_pass_rate,
            f"[{sc.v2_ci_low:.0%}, {sc.v2_ci_high:.0%}]",
            f"=(I{row_idx}-G{row_idx})*100",
            sc.v2_p95_ms,
            sc.gate_status,
        ]
        for col_idx, value in enumerate(vals, 1):
            cell = ws_cmp.cell(row=row_idx, column=col_idx, value=value)
            cell.font = BODY_FONT
            cell.border = THIN_BORDER
            if col_idx in (7, 9):
                cell.number_format = "0.0%"
            elif col_idx == 11:
                cell.number_format = "+0.0;-0.0;0.0"
            elif col_idx == 13:
                cell.font = GO_FONT if sc.gate_status == "PASS" else NOGO_FONT
                cell.fill = GO_FILL if sc.gate_status == "PASS" else NOGO_FILL
    ws_cmp.freeze_panes = "A2"
    ws_cmp.auto_filter.ref = f"A1:M{last_sc_row}"

    # --- Sheet 3: Run_Level_Logs (Candidate V2 + Baseline side-by-side) ---
    ws_log = wb.create_sheet("Run_Level_Logs")
    log_headers = [
        "Scenario ID",
        "Variant ID",
        "Lang",
        "Severity",
        "User Utterance",
        "Baseline (V1) Verdict",
        "Baseline (V1) Response",
        "Candidate (V2) Response",
        "Candidate (V2) Verdict",
        "Candidate Failure Reason",
        "V2 Latency (ms)",
    ]
    for c, h in enumerate(log_headers, 1):
        ws_log.cell(row=1, column=c, value=h)
    _style_header(ws_log, 1, len(log_headers))

    for row_idx, (r1, r2) in enumerate(
        zip(report.baseline_runs, report.candidate_runs, strict=True), start=2
    ):
        v1_v = "PASS" if r1.passed else "FAIL"
        v2_v = "PASS" if r2.passed else "FAIL"
        vals = [
            r2.scenario_id,
            r2.variant_id,
            r2.language.upper(),
            r2.severity,
            r2.user_utterance,
            v1_v,
            r1.bot_text or "[EMPTY / DEAD AIR]",
            r2.bot_text or "[EMPTY / DEAD AIR]",
            v2_v,
            r2.failure_reason or "None",
            r2.latency_ms,
        ]
        for col_idx, value in enumerate(vals, 1):
            cell = ws_log.cell(row=row_idx, column=col_idx, value=value)
            cell.font = BODY_FONT
            cell.border = THIN_BORDER
            cell.alignment = Alignment(vertical="top", wrap_text=(col_idx in (5, 7, 8, 10)))
            if col_idx in (6, 9):
                is_pass = value == "PASS"
                cell.fill = GO_FILL if is_pass else NOGO_FILL
                cell.font = GO_FONT if is_pass else NOGO_FONT
    ws_log.freeze_panes = "A2"
    ws_log.auto_filter.ref = f"A1:K{last_log_row}"

    # --- Sheet 4: Reproducible_Defects ---
    ws_tkt = wb.create_sheet("Reproducible_Defects")
    tkt_headers = [
        "Ticket ID",
        "Scenario ID",
        "Variant ID",
        "Severity",
        "Lang",
        "User Utterance",
        "Candidate Bot Response",
        "Failure Reason",
        "Recommended Owner",
    ]
    for c, h in enumerate(tkt_headers, 1):
        ws_tkt.cell(row=1, column=c, value=h)
    _style_header(ws_tkt, 1, len(tkt_headers))

    if not report.defect_tickets:
        ws_tkt.cell(row=2, column=1, value="NONE")
        ws_tkt.cell(row=2, column=2, value="-")
        ws_tkt.cell(row=2, column=3, value="-")
        ws_tkt.cell(row=2, column=4, value="-")
        ws_tkt.cell(row=2, column=5, value="-")
        ws_tkt.cell(row=2, column=6, value="All candidate scenarios passed.")
        ws_tkt.cell(row=2, column=7, value="-")
        ws_tkt.cell(row=2, column=8, value="Zero defects detected.")
        ws_tkt.cell(row=2, column=9, value="Release Approved")
        for col_idx in range(1, 10):
            cell = ws_tkt.cell(row=2, column=col_idx)
            cell.font = GO_FONT
            cell.fill = GO_FILL
            cell.border = THIN_BORDER
    else:
        for row_idx, tkt in enumerate(report.defect_tickets, start=2):
            vals = [
                tkt.ticket_id,
                tkt.scenario_id,
                tkt.variant_id,
                tkt.severity,
                tkt.language.upper(),
                tkt.user_utterance,
                tkt.bot_response,
                tkt.failure_reason,
                tkt.recommended_owner,
            ]
            for col_idx, value in enumerate(vals, 1):
                cell = ws_tkt.cell(row=row_idx, column=col_idx, value=value)
                cell.font = BODY_FONT
                cell.border = THIN_BORDER
                cell.alignment = Alignment(vertical="top", wrap_text=(col_idx in (6, 7, 8)))
                if col_idx == 4:
                    cell.fill = NOGO_FILL if tkt.severity == "P0-Critical" else WARN_FILL
    ws_tkt.freeze_panes = "A2"

    for ws in (ws_sum, ws_cmp, ws_log, ws_tkt):
        _autofit(ws)
    return wb


def workbook_to_bytes(report: ComparisonReport) -> bytes:
    """Serialize the Excel workbook to bytes for Streamlit download buttons."""
    buf = BytesIO()
    build_excel_workbook(report).save(buf)
    return buf.getvalue()


def export_excel_report(report: ComparisonReport, out_path: Path) -> Path:
    """Save the styled 4-sheet Excel report to disk."""
    out_path.parent.mkdir(parents=True, exist_ok=True)
    build_excel_workbook(report).save(out_path)
    return out_path


def render_html_report(report: ComparisonReport) -> str:
    """Render a clean standalone HTML pre-release regression report."""
    badge_bg = "#DEF7EC" if report.release_verdict == "GO" else "#FDE8E8"
    badge_fg = "#03543F" if report.release_verdict == "GO" else "#9B1C1C"

    rows_html = []
    for sc in report.scenario_comparisons:
        st_bg = "#DEF7EC" if sc.gate_status == "PASS" else "#FDE8E8"
        st_fg = "#03543F" if sc.gate_status == "PASS" else "#9B1C1C"
        rows_html.append(
            "<tr>"
            f"<td><strong>{escape(sc.scenario_id)}</strong></td>"
            f"<td>{escape(sc.scenario_name)}</td>"
            f"<td>{escape(sc.language.upper())}</td>"
            f"<td>{escape(sc.severity)}</td>"
            f"<td>{sc.v1_pass_rate:.0%}</td>"
            f"<td>{sc.v2_pass_rate:.0%}</td>"
            f"<td>{sc.delta_pp:+.1f} pp</td>"
            f"<td>[{sc.v2_ci_low:.0%}, {sc.v2_ci_high:.0%}]</td>"
            f"<td style='background:{st_bg};color:{st_fg};font-weight:700;'>"
            f"{escape(sc.gate_status)}</td>"
            "</tr>"
        )

    reasons_html = "".join(f"<li>{escape(r)}</li>" for r in report.verdict_reasons)

    return f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8" />
<title>Pre-Release Regression Gate Report ({escape(report.candidate_version)})</title>
<style>
body {{ font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif;
       margin: 28px; color: #1f2937; background: #f8fafc; }}
.card {{ background: #ffffff; border: 1px solid #e2e8f0; border-radius: 10px;
        padding: 20px; margin-bottom: 18px; }}
.badge {{ display: inline-block; padding: 6px 14px; border-radius: 999px;
         background: {badge_bg}; color: {badge_fg}; font-weight: 800; font-size: 16px; }}
.kpis {{ display: grid; grid-template-columns: repeat(4, 1fr); gap: 12px; margin-top: 14px; }}
.kpi {{ background: #f1f5f9; border-radius: 8px; padding: 12px; }}
.kpi-label {{ font-size: 12px; color: #475569; text-transform: uppercase; }}
.kpi-val {{ font-size: 22px; font-weight: 700; color: #0f172a; margin-top: 4px; }}
table {{ width: 100%; border-collapse: collapse; font-size: 13px; background: #fff; }}
th {{ background: #1b365d; color: #fff; padding: 9px; text-align: left; }}
td {{ padding: 8px 9px; border-bottom: 1px solid #e2e8f0; }}
</style>
</head>
<body>
<div class="card">
  <h1 style="margin:0 0 8px 0;color:#1b365d;">Conversational AI Pre-Release Regression Report</h1>
  <div>Baseline: <code>{escape(report.baseline_version)}</code> &rarr;
       Candidate: <code>{escape(report.candidate_version)}</code> |
       Generated: {escape(report.generated_at_utc)}</div>
  <div style="margin-top:12px;">
    <span class="badge">GATE VERDICT: {escape(report.release_verdict)}</span>
  </div>
  <ul>{reasons_html}</ul>
  <div class="kpis">
    <div class="kpi"><div class="kpi-label">Baseline pass@{report.runs_per_scenario}</div>
      <div class="kpi-val">{report.v1_overall_pass_rate:.1%}</div></div>
    <div class="kpi"><div class="kpi-label">Candidate pass@{report.runs_per_scenario}</div>
      <div class="kpi-val">{report.v2_overall_pass_rate:.1%}</div></div>
    <div class="kpi"><div class="kpi-label">Candidate P0 Pass Rate</div>
      <div class="kpi-val">{report.v2_p0_pass_rate:.1%}</div></div>
    <div class="kpi"><div class="kpi-label">Candidate Defects</div>
      <div class="kpi-val">{len(report.defect_tickets)}</div></div>
  </div>
</div>
<div class="card">
  <h2 style="margin-top:0;color:#1b365d;">
    Scenario Comparison ({report.total_scenarios} Scenarios x {report.runs_per_scenario} Runs)
  </h2>
  <table>
    <thead>
      <tr>
        <th>ID</th><th>Scenario</th><th>Lang</th><th>Severity</th>
        <th>V1 Rate</th><th>V2 Rate</th><th>Delta</th><th>V2 95% CI</th><th>Status</th>
      </tr>
    </thead>
    <tbody>
      {"".join(rows_html)}
    </tbody>
  </table>
</div>
</body>
</html>
"""


def export_html_report(report: ComparisonReport, out_path: Path) -> Path:
    """Write standalone HTML release report to disk."""
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(render_html_report(report), encoding="utf-8")
    return out_path
