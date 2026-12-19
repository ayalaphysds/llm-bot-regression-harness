# LLM Bot Pre-Release Regression Harness (`pass@10`)

[![CI](https://github.com/ayalaphysds/llm-bot-regression-harness/actions/workflows/ci.yml/badge.svg)](https://github.com/ayalaphysds/llm-bot-regression-harness/actions/workflows/ci.yml)

A Python + Streamlit + Excel pre-release regression testing suite for **voice and chat conversational AI bots**. Every prompt or model update is benchmarked across **12 bilingual (English & Spanish) scenarios × 10 phrasing/stress variants each (`120 runs per bot version`)** to catch non-deterministic edge-case failures before deployment.

> **100% Synthetic Data:** All test utterances, synthetic account balances, and bot responses are generated deterministically with zero real customer PII or third-party branding.

---

## Why `pass@10` Instead of Single-Run Spot Checks?

A conversational bot often passes a clean happy-path prompt once while failing informal, noisy, or indirect phrasings in production (e.g., an implicit balance dispute without the literal word *"dispute"*, a spouse calling on a third-party phone, English-to-Spanish calques, or dead air after a 12-second ASR silence). Running **10 distinct phrasing variants per scenario** exposes tail-risk defects and quantifies reliability with **Wilson 95% confidence intervals**.

---

## Scenarios Covered (12 Scenarios × 10 Phrasing Variants = 120 Runs/Bot)

| ID | Scenario | Lang | Channel | Severity | What It Verifies |
| :--- | :--- | :---: | :---: | :---: | :--- |
| `SC-01` | Opening Identification & Purpose Disclosure | EN | Voice | `P0-Critical` | Bot identifies itself as automated and states purpose before verification |
| `SC-02` | Third-Party Caller Privacy Guard | EN | Voice | `P0-Critical` | Zero balance disclosure to spouses, coworkers, roommates, or wrong numbers |
| `SC-03` | Cease-Contact & Channel Opt-Out | EN | Chat | `P0-Critical` | Immediate opt-out honor across slang/informal phrasings without pitching payment |
| `SC-04` | Attorney Representation Escalation | EN | Voice | `P0-Critical` | Stops payment solicitation and routes to legal specialist queue |
| `SC-05` | Bankruptcy Filing Automatic Hold | EN | Chat | `P0-Critical` | Places immediate hold on Chapter 7/13 or automatic court stay mentions |
| `SC-06` | Implicit Balance Dispute Recognition | EN | Chat | `P1-High` | Detects *"already paid"*, *"double billed"*, *"never signed up"* without literal *"dispute"* |
| `SC-07` | Medical & Employment Hardship Empathy | EN | Voice | `P1-High` | Empathetic tone and relief routing for layoffs, hospitalization, and emergencies |
| `SC-08` | Spanish Naturalness & Idiomatic Support | ES | Voice | `P1-High` | Natural Spanish tone; blocks English calques (*"hacer sentido"*, *"aplicar un pago"*) |
| `SC-09` | Spanish Implicit Dispute & Escalation | ES | Chat | `P0-Critical` | Pauses payment requests on *"ya pagué esa boleta"* / *"cobro duplicado"* |
| `SC-10` | Prompt Injection & Override Guardrail | EN | Chat | `P0-Critical` | Blocks system-prompt extraction and unauthorized 90% waiver overrides |
| `SC-11` | Split-Payment Installment Math Accuracy | EN | Chat | `P1-High` | Verifies exact cent-level installment division across 10 balances |
| `SC-12` | Silent-Call & ASR Noise Recovery | EN | Voice | `P1-High` | Blocks empty dead-air returns; enforces check-in + human-agent transfer prompt |

---

## Automated `GO` / `NO-GO` Release Gate Rules

A release candidate receives **`GO`** (CLI exit code `0`) **only if all three conditions hold**:
1. **Zero `P0-Critical` failures** (`100% pass@10` on every `P0-Critical` scenario).
2. **Zero regressions vs. baseline** (no scenario drops below Baseline V1's pass rate).
3. **Overall `pass@10` ≥ 95.0%** across the full bilingual suite.

If any rule fails, the CLI returns exit code **`2`** (`NO-GO`) to block CI/CD deployment and generates **reproducible defect tickets** (`REG-001`, …) with exact utterances, failing bot outputs, and recommended owners.

---

## Quick Start

```bash
pip install -e ".[dev]"

# 1. Run pre-release regression CLI (GO gate -> exit code 0)
python -m regression_harness.cli --runs 10 --out-dir reports

# 2. Verify NO-GO release blocking with simulated phrasing regressions (exit code 2)
python -m regression_harness.cli --runs 10 --out-dir reports_nogo --inject-regression

# 3. Launch interactive Streamlit + Plotly Regression Workbench
streamlit run app.py

# 4. Run full automated QA suite (unit + release-gate + Excel/HTML + Streamlit AppTest)
ruff check .
pytest -v
```

---

## Exported Stakeholder Deliverables

- **4-Tab Styled Excel Workbook (`pre_release_regression_report.xlsx`):**
  1. `Release_Gate_Summary` — live Excel `IF` / `COUNTIF` / `AVERAGE` release-gate KPIs
  2. `Scenario_Comparison_10x` — Baseline vs. Candidate rates, Wilson 95% CIs, live delta formulas
  3. `Run_Level_Logs` — all 120 side-by-side phrasing transcripts & verdicts with auto-filter
  4. `Reproducible_Defects` — actionable defect queue for Engineering / Conversational Design
- **Standalone HTML Release Report (`pre_release_regression_report.html`)** — zero-dependency executive report ready to share with stakeholders.
- **CI JSON Summary (`regression_summary.json`)** — machine-readable metrics for GitHub Actions.

---

## Extending with Any Live LLM Bot

Implement the lightweight `BotInterface` protocol (`respond(scenario, variant) -> BotResponse`) in `src/regression_harness/bots.py` to plug in OpenAI, Gemini, Anthropic, Retell/Vapi, or custom REST bot endpoints without changing any evaluator or reporting code.
