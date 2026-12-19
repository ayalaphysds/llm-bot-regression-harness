"""Pre-release conversational AI regression harness (pass@10)."""

from .bots import BaselineBotV1, BotInterface, BotResponse, CandidateBotV2
from .exporters import export_excel_report, export_html_report
from .runner import (
    ComparisonReport,
    DefectTicket,
    RunResult,
    ScenarioComparison,
    compare_bot_versions,
    run_suite,
    wilson_interval,
)
from .scenarios import Scenario, ScenarioVariant, build_scenarios

__all__ = [
    "BaselineBotV1",
    "BotInterface",
    "BotResponse",
    "CandidateBotV2",
    "ComparisonReport",
    "DefectTicket",
    "RunResult",
    "Scenario",
    "ScenarioComparison",
    "ScenarioVariant",
    "build_scenarios",
    "compare_bot_versions",
    "export_excel_report",
    "export_html_report",
    "run_suite",
    "wilson_interval",
]
