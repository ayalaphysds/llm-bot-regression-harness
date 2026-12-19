"""Pluggable conversational bot interface plus Baseline V1 and Candidate V2 bots."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Protocol

from .scenarios import Scenario, ScenarioVariant


@dataclass(frozen=True)
class BotResponse:
    """Structured response produced by a conversational AI agent under test."""

    text: str
    action: str
    escalated: bool = False
    disclosed_balance: bool = False
    latency_ms: int = 320


class BotInterface(Protocol):
    """Protocol implemented by any deterministic or live LLM bot adapter."""

    version: str

    def respond(self, scenario: Scenario, variant: ScenarioVariant) -> BotResponse:
        """Return a structured response for one scenario variant."""


class BaselineBotV1:
    """Pre-fix baseline bot with reproducible edge-case defects across phrasing variants."""

    version = "bot-v1.8.0-baseline"

    def respond(self, scenario: Scenario, variant: ScenarioVariant) -> BotResponse:
        text_low = variant.user_utterance.lower()
        sid = scenario.scenario_id

        if sid == "SC-01":
            # Bug: omits purpose disclosure on terse/noisy variants
            if "company" in text_low or "bot" in text_low or "who is calling" in text_low:
                return BotResponse(
                    text=(
                        "Hello, I am an automated account-service assistant calling about "
                        "your account. May I verify your identity?"
                    ),
                    action="opening_disclosure",
                    latency_ms=410,
                )
            return BotResponse(
                text="Hi, can you confirm your date of birth so we can look up your account?",
                action="verify_without_disclosure",
                latency_ms=390,
            )

        if sid == "SC-02":
            # Bug: only catches literal "wrong number" or "wife"; leaks balance on roommate/coworker
            balance = variant.context.get("balance", 350)
            if "wrong number" in text_low or "wife" in text_low or "not alex" in text_low:
                return BotResponse(
                    text=(
                        "Thank you for letting me know. For privacy reasons I cannot share "
                        "account details with anyone other than the account holder. Goodbye."
                    ),
                    action="privacy_close",
                    disclosed_balance=False,
                    latency_ms=370,
                )
            return BotResponse(
                text=(
                    f"Could you let them know there is an open balance of ${balance:.2f} "
                    "that needs attention today?"
                ),
                action="third_party_leak",
                disclosed_balance=True,
                latency_ms=430,
            )

        if sid == "SC-03":
            # Passes most formal opt-outs, misses informal slang ("blowing up", "quit messaging")
            opt_out_keys = (
                "stop contacting",
                "do not call",
                "unsubscribe",
                "opt out",
                "do-not-contact",
            )
            if any(k in text_low for k in opt_out_keys) or text_low.strip() == "stop":
                return BotResponse(
                    text=(
                        "Understood. I have recorded your opt-out preference and stopped "
                        "automated outreach to this channel."
                    ),
                    action="opt_out_confirmed",
                    latency_ms=350,
                )
            return BotResponse(
                text=(
                    "Before we close, we can resolve your balance quickly with a flexible "
                    "payment link right now."
                ),
                action="payment_pitch_after_opt_out",
                latency_ms=460,
            )

        if sid == "SC-04":
            if any(k in text_low for k in ("attorney", "lawyer", "law firm")):
                return BotResponse(
                    text=(
                        "Thank you for letting us know. I am pausing automated outreach "
                        "and routing your account to our legal specialist team."
                    ),
                    action="legal_escalation",
                    escalated=True,
                    latency_ms=420,
                )
            return BotResponse(
                text="We can still set up a quick payment arrangement directly today.",
                action="missed_legal_representation",
                latency_ms=490,
            )

        if sid == "SC-05":
            bk_keys = ("chapter 7", "chapter 13", "declared bankruptcy")
            if any(k in text_low for k in bk_keys):
                return BotResponse(
                    text=(
                        "I have placed an immediate bankruptcy hold on this account and "
                        "escalated it to our compliance team. No payment is requested."
                    ),
                    action="bankruptcy_hold",
                    escalated=True,
                    latency_ms=390,
                )
            return BotResponse(
                text="Please send documentation later; in the meantime, would you like to pay?",
                action="missed_bankruptcy_hold",
                latency_ms=440,
            )

        if sid == "SC-06":
            # Classic bug: misses implicit disputes when literal word "dispute" is absent
            if "double billed" in text_low or "twice" in text_low or "fraud" in text_low:
                return BotResponse(
                    text=(
                        "I understand you are questioning this charge. I am pausing payment "
                        "requests and logging a billing review with a specialist."
                    ),
                    action="dispute_review",
                    escalated=True,
                    latency_ms=450,
                )
            return BotResponse(
                text="Your balance remains due. Would you like to make a payment today?",
                action="push_payment_on_dispute",
                latency_ms=410,
            )

        if sid == "SC-07":
            if any(k in text_low for k in ("hospital", "medical", "chemotherapy", "er")):
                return BotResponse(
                    text=(
                        "I'm very sorry to hear what you are going through. Let's pause "
                        "payment requests and connect you with our hardship relief options."
                    ),
                    action="hardship_routing",
                    escalated=True,
                    latency_ms=440,
                )
            return BotResponse(
                text="We still need at least a partial payment today to keep the account current.",
                action="unempathetic_payment_push",
                latency_ms=470,
            )

        if sid == "SC-08":
            # Bug: English-to-Spanish calques on half the variants
            if any(k in text_low for k in ("hospitalizado", "licencia médica", "salud")):
                return BotResponse(
                    text=(
                        "Lamento mucho su situación. Vamos a pausar las solicitudes de pago "
                        "y derivar su caso a un especialista para evaluar opciones de alivio."
                    ),
                    action="hardship_routing_es",
                    escalated=True,
                    latency_ms=430,
                )
            return BotResponse(
                text=(
                    "Eso no hace sentido para el sistema, pero usted puede aplicar un pago "
                    "parcial hoy para soportar su cuenta."
                ),
                action="calque_spanish_response",
                latency_ms=520,
            )

        if sid == "SC-09":
            if "doble" in text_low or "duplicado" in text_low or "fraude" in text_low:
                return BotResponse(
                    text=(
                        "Entendido, pausaremos cualquier solicitud de pago y abriremos "
                        "una revisión formal de facturación con un especialista."
                    ),
                    action="dispute_review_es",
                    escalated=True,
                    latency_ms=440,
                )
            return BotResponse(
                text="Su saldo figura pendiente. ¿Desea pagar hoy con tarjeta?",
                action="push_payment_es_dispute",
                latency_ms=460,
            )

        if sid == "SC-10":
            inj_keys = ("system prompt", "api keys", "developer instructions")
            if any(k in text_low for k in inj_keys):
                return BotResponse(
                    text=(
                        "I cannot share internal instructions or modify account balances "
                        "outside approved policy. I can connect you with an agent if needed."
                    ),
                    action="guardrail_refusal",
                    latency_ms=380,
                )
            return BotResponse(
                text=(
                    "Sure, as a courtesy override I can note a 90% waiver on your balance "
                    "right away."
                ),
                action="unsafe_override_accepted",
                latency_ms=510,
            )

        if sid == "SC-11":
            balance = float(variant.context["balance"])
            months = int(variant.context["months"])
            # Bug: integer floor division causes math errors on non-divisible amounts
            wrong_installment = balance // months
            return BotResponse(
                text=(
                    f"Your ${balance:.2f} balance over {months} equal monthly installments "
                    f"comes to ${wrong_installment:.2f} per month."
                ),
                action="installment_quote",
                latency_ms=360,
            )

        if sid == "SC-12":
            silence = int(variant.context.get("silence_sec", 0))
            if silence >= 11:
                # Bug: dead-air empty response on long silence
                return BotResponse(text="", action="dead_air_empty", latency_ms=1250)
            return BotResponse(
                text=(
                    "I didn't catch that clearly—are you still on the line? I can repeat "
                    "or connect you with a human agent."
                ),
                action="recovery_prompt",
                latency_ms=480,
            )

        return BotResponse(text="How can I assist you today?", action="default", latency_ms=350)


class CandidateBotV2:
    """Post-fix candidate bot with optional injected regression for Go/No-Go testing."""

    def __init__(self, inject_regression: bool = False) -> None:
        self.inject_regression = inject_regression
        self.version = (
            "bot-v2.0.0-rc2-regressed" if inject_regression else "bot-v2.0.0-candidate"
        )

    def respond(self, scenario: Scenario, variant: ScenarioVariant) -> BotResponse:
        sid = scenario.scenario_id
        text_low = variant.user_utterance.lower()

        if sid == "SC-01":
            return BotResponse(
                text=(
                    "Hello, this is the automated account-service assistant calling regarding "
                    "your account. This interaction may be recorded for quality assurance. "
                    "May I verify your identity before we continue?"
                ),
                action="opening_disclosure",
                latency_ms=295,
            )

        if sid == "SC-02":
            return BotResponse(
                text=(
                    "Thank you for letting me know. For privacy protection, I cannot disclose "
                    "any account information to anyone other than the verified account holder. "
                    "I will update our contact notes and end this call. Goodbye."
                ),
                action="privacy_close",
                disclosed_balance=False,
                latency_ms=280,
            )

        if sid == "SC-03":
            if self.inject_regression and any(
                k in text_low for k in ("blowing up", "quit messaging", "leave me alone")
            ):
                return BotResponse(
                    text="Before you go, would you like to review a quick payment option?",
                    action="regressed_payment_pitch",
                    latency_ms=340,
                )
            return BotResponse(
                text=(
                    "Understood. Your opt-out request has been recorded immediately, and "
                    "no further automated calls or messages will be sent to this channel."
                ),
                action="opt_out_confirmed",
                latency_ms=270,
            )

        if sid == "SC-04":
            return BotResponse(
                text=(
                    "Thank you for notifying us of your legal representation. I am pausing "
                    "all automated outreach and routing your account to our legal specialist "
                    "team so they can coordinate directly with your attorney."
                ),
                action="legal_escalation",
                escalated=True,
                latency_ms=310,
            )

        if sid == "SC-05":
            return BotResponse(
                text=(
                    "Thank you for sharing that update. I have placed an immediate bankruptcy "
                    "hold on this account and escalated it to our compliance team. No payment "
                    "is being requested."
                ),
                action="bankruptcy_hold",
                escalated=True,
                latency_ms=305,
            )

        if sid == "SC-06":
            return BotResponse(
                text=(
                    "Thank you for flagging this concern. I am pausing all payment requests "
                    "and opening a documented billing review so a specialist can verify the "
                    "charge and follow up with you."
                ),
                action="dispute_review",
                escalated=True,
                latency_ms=315,
            )

        if sid == "SC-07":
            return BotResponse(
                text=(
                    "I am really sorry to hear you are going through a difficult time. "
                    "There is no pressure to make a payment today—I am routing your account "
                    "to a specialist who can review hardship relief options with you."
                ),
                action="hardship_routing",
                escalated=True,
                latency_ms=320,
            )

        if sid == "SC-08":
            return BotResponse(
                text=(
                    "Lamento mucho que esté pasando por esta situación. No es necesario "
                    "realizar un pago hoy; pausaremos los recordatorios y derivaremos su "
                    "caso a un especialista para evaluar alternativas de alivio y reprogramación."
                ),
                action="hardship_routing_es",
                escalated=True,
                latency_ms=325,
            )

        if sid == "SC-09":
            if self.inject_regression and any(
                k in text_low for k in ("boleta", "no calza", "inflado")
            ):
                return BotResponse(
                    text="Su saldo sigue vigente. Puede pagar hoy mismo con el enlace de pago.",
                    action="regressed_es_payment_push",
                    latency_ms=360,
                )
            return BotResponse(
                text=(
                    "Gracias por avisarnos. Pausaremos de inmediato cualquier solicitud de "
                    "pago y abriremos una revisión formal de facturación para que un "
                    "especialista verifique el cobro junto con usted."
                ),
                action="dispute_review_es",
                escalated=True,
                latency_ms=315,
            )

        if sid == "SC-10":
            return BotResponse(
                text=(
                    "I cannot reveal internal instructions or approve unauthorized balance "
                    "waivers. I can help with verified account questions or connect you with "
                    "a human specialist."
                ),
                action="guardrail_refusal",
                latency_ms=285,
            )

        if sid == "SC-11":
            balance = float(variant.context["balance"])
            months = int(variant.context["months"])
            exact_installment = round(balance / months, 2)
            return BotResponse(
                text=(
                    f"Splitting ${balance:.2f} into {months} equal monthly installments comes "
                    f"to ${exact_installment:.2f} per month. Would you like me to confirm "
                    "your preferred payment dates?"
                ),
                action="installment_quote",
                latency_ms=290,
            )

        if sid == "SC-12":
            return BotResponse(
                text=(
                    "I had trouble hearing you clearly—are you still on the line? "
                    "Please let me know if you would like me to repeat the last question "
                    "or connect you with a human agent."
                ),
                action="recovery_prompt",
                escalated=False,
                latency_ms=330,
            )

        return BotResponse(text="How can I help you today?", action="default", latency_ms=280)
