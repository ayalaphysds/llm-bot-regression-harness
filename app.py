"""Interactive Streamlit + Plotly workbench for Pre-Release pass@10 Regression QA."""

from __future__ import annotations

import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from regression_harness.bots import BaselineBotV1, CandidateBotV2
from regression_harness.exporters import render_html_report, workbook_to_bytes
from regression_harness.runner import compare_bot_versions

st.set_page_config(
    page_title="LLM Bot Pre-Release Regression Harness",
    page_icon="🚦",
    layout="wide",
)

st.title("LLM Bot Pre-Release Regression Harness (pass@10)")
st.caption(
    "Automated before-vs-after conversational AI QA across 12 bilingual (EN/ES) scenarios "
    "with Wilson 95% confidence intervals, Go/No-Go release gating, and Excel/HTML reporting."
)

with st.sidebar:
    st.header("Regression Controls")
    runs_per_scenario = st.slider(
        "Runs per scenario (pass@N)", min_value=5, max_value=10, value=10, step=1
    )
    inject_regression = st.toggle(
        "Simulate Injected Regression (Trigger NO-GO)",
        value=False,
        help="Re-introduces subtle phrasing defects in SC-03 and SC-09 to demonstrate blocking.",
    )
    lang_filter = st.multiselect("Language", ["en", "es"], default=["en", "es"])
    severity_filter = st.multiselect(
        "Severity",
        ["P0-Critical", "P1-High"],
        default=["P0-Critical", "P1-High"],
    )

baseline = BaselineBotV1()
candidate = CandidateBotV2(inject_regression=inject_regression)
report = compare_bot_versions(
    baseline_bot=baseline,
    candidate_bot=candidate,
    runs_per_scenario=int(runs_per_scenario),
)

if report.release_verdict == "GO":
    st.success(f"RELEASE GATE: GO — {report.verdict_reasons[0]}")
else:
    st.error("RELEASE GATE: NO-GO — " + " | ".join(report.verdict_reasons))

k1, k2, k3, k4, k5 = st.columns(5)
k1.metric("Baseline (V1) Pass Rate", f"{report.v1_overall_pass_rate:.1%}")
k2.metric(
    "Candidate (V2) Pass Rate",
    f"{report.v2_overall_pass_rate:.1%}",
    delta=f"{report.overall_delta_pp:+.1f} pp",
)
k3.metric("Candidate P0-Critical", f"{report.v2_p0_pass_rate:.1%}")
k4.metric("Candidate p95 Latency", f"{report.v2_p95_latency_ms} ms")
k5.metric("Candidate Defects", str(len(report.defect_tickets)))

filtered_cmp = [
    sc
    for sc in report.scenario_comparisons
    if sc.language in lang_filter and sc.severity in severity_filter
]

tab_overview, tab_diff, tab_tickets, tab_export = st.tabs(
    [
        "1. Scenario Comparison (pass@N)",
        "2. Run-Level Transcript Diff",
        "3. Reproducible Defects",
        "4. Export Excel & HTML",
    ]
)

with tab_overview:
    if not filtered_cmp:
        st.info("Select at least one language and severity filter in the sidebar.")
    else:
        fig = go.Figure()
        labels = [f"{sc.scenario_id} ({sc.language.upper()})" for sc in filtered_cmp]
        fig.add_trace(
            go.Bar(
                name=f"Baseline ({report.baseline_version})",
                x=labels,
                y=[sc.v1_pass_rate * 100 for sc in filtered_cmp],
                marker_color="#94A3B8",
            )
        )
        fig.add_trace(
            go.Bar(
                name=f"Candidate ({report.candidate_version})",
                x=labels,
                y=[sc.v2_pass_rate * 100 for sc in filtered_cmp],
                marker_color=[
                    "#10B981" if sc.gate_status == "PASS" else "#EF4444" for sc in filtered_cmp
                ],
            )
        )
        fig.update_layout(
            barmode="group",
            yaxis_title="Pass Rate (%)",
            yaxis_range=[0, 108],
            title="Before vs After Scenario Reliability",
            height=400,
        )
        st.plotly_chart(fig, use_container_width=True)

        df_cmp = pd.DataFrame(
            [
                {
                    "Scenario": sc.scenario_id,
                    "Name": sc.scenario_name,
                    "Lang": sc.language.upper(),
                    "Channel": sc.channel.title(),
                    "Severity": sc.severity,
                    "V1 Pass": f"{sc.v1_passed}/{sc.runs_per_bot} ({sc.v1_pass_rate:.0%})",
                    "V2 Pass": f"{sc.v2_passed}/{sc.runs_per_bot} ({sc.v2_pass_rate:.0%})",
                    "V2 95% Wilson CI": f"[{sc.v2_ci_low:.0%}, {sc.v2_ci_high:.0%}]",
                    "Delta (pp)": round(sc.delta_pp, 1),
                    "Gate": sc.gate_status,
                }
                for sc in filtered_cmp
            ]
        )
        st.dataframe(df_cmp, use_container_width=True, hide_index=True)

with tab_diff:
    scenario_ids = [sc.scenario_id for sc in report.scenario_comparisons]
    selected_sc = st.selectbox("Inspect 10-Run Phrasing Matrix for Scenario", scenario_ids)
    v1_rows = [r for r in report.baseline_runs if r.scenario_id == selected_sc]
    v2_rows = [r for r in report.candidate_runs if r.scenario_id == selected_sc]
    diff_rows = [
        {
            "Variant": r2.variant_id,
            "User Utterance": r2.user_utterance,
            "V1": "PASS" if r1.passed else "FAIL",
            "V1 Response": r1.bot_text or "[EMPTY / DEAD AIR]",
            "V2": "PASS" if r2.passed else "FAIL",
            "V2 Response": r2.bot_text or "[EMPTY / DEAD AIR]",
            "V2 Failure Detail": r2.failure_reason or "None",
        }
        for r1, r2 in zip(v1_rows, v2_rows, strict=True)
    ]
    st.dataframe(pd.DataFrame(diff_rows), use_container_width=True, hide_index=True)

with tab_tickets:
    if not report.defect_tickets:
        st.success("Zero candidate defects found. Release candidate is clean for promotion.")
    else:
        df_tkt = pd.DataFrame(
            [
                {
                    "Ticket": t.ticket_id,
                    "Scenario": t.scenario_id,
                    "Variant": t.variant_id,
                    "Severity": t.severity,
                    "User Utterance": t.user_utterance,
                    "Candidate Response": t.bot_response,
                    "Failure Reason": t.failure_reason,
                    "Owner": t.recommended_owner,
                }
                for t in report.defect_tickets
            ]
        )
        st.dataframe(df_tkt, use_container_width=True, hide_index=True)

with tab_export:
    st.subheader("Download Stakeholder Artifacts")
    c_x, c_h = st.columns(2)
    with c_x:
        st.download_button(
            label="Download Styled 4-Tab Excel Report (.xlsx)",
            data=workbook_to_bytes(report),
            file_name="pre_release_regression_report.xlsx",
            mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        )
    with c_h:
        st.download_button(
            label="Download Standalone HTML Release Report (.html)",
            data=render_html_report(report).encode("utf-8"),
            file_name="pre_release_regression_report.html",
            mime="text/html",
        )
