"""Deterministic regular expression and keyword-based supplier message parser.

Adheres strictly to ARCHITECTURE.md §13.2 and Prompt 5.1 Sections 1 and 2:
- Zero cloud API dependency.
- Clause-level negation and resolution detection:
  e.g., "No disruption is expected, but shipment is delayed by 3 days." -> CONFIRMED_DELAY.
  e.g., "Shipment is not delayed, and delivery remains on schedule." -> NORMAL_STATUS.
  e.g., "Port congestion is no longer affecting shipments." -> NORMAL_STATUS.
- Unclassified state: Unrecognized messages without risk or normal indicators
  are explicitly classified as UNCLASSIFIED (reported_delay_days=None, is_delay_confirmed=False).
- Deterministic extraction of explicit delay duration (positive integer).
- Extraction of exact evidence sentence.
- Distinguishes confirmed delays from potential disruptions without inventing delays.
- Safeguards against unrelated numbers, negations, and resolved disruptions.
- Documents business/working days handling transparently.
"""

from __future__ import annotations

from dataclasses import dataclass
import re
from typing import Final, List, Optional, Tuple

from src.supplier_risk.models import RiskStatus


@dataclass(frozen=True)
class ParsedMessageResult:
    """Detailed result of supplier message text analysis."""

    raw_text: str
    status: RiskStatus
    reported_delay_days: Optional[int]  # Positive int if confirmed; None if disruption or unclassified; 0 if normal
    is_delay_confirmed: bool  # True strictly for confirmed delays
    evidence_sentence: str  # Exact sentence supporting classification
    confidence_score: float  # Deterministic rule confidence in [0.0, 1.0]
    match_rule: str  # Identifier of rule that triggered classification
    is_business_days: bool  # True if text explicitly mentioned working/business days
    explanation: str  # Human-auditable classification rationale


# =============================================================================
# Regex Patterns
# =============================================================================

# 1. Confirmed delay patterns (extracts digit and optional business/working qualifier)
CONFIRMED_DELAY_PATTERNS: Final[List[Tuple[re.Pattern, str]]] = [
    (
        re.compile(
            r"\b(?:delayed|delay|postponed|postponement)\s+(?:by|of|for)\s+(\d+)\s*(business|working)?\s*days?\b",
            re.IGNORECASE,
        ),
        "REGEX_DELAY_BY_OF_DAYS",
    ),
    (
        re.compile(
            r"\bdelay\s+of\s+(\d+)\s*(business|working)?\s*days?\b",
            re.IGNORECASE,
        ),
        "REGEX_DELAY_OF_DAYS",
    ),
    (
        re.compile(
            r"\b(?:arrive|arriving|delivery|deliver|dispatch|order|shipment)\s+(?:is\s+|will\s+be\s+|has\s+been\s+)?(?:scheduled\s+)?(?:delayed\s+by\s+)?(\d+)\s*(business|working)?\s*days?\s+(?:later|late)\b",
            re.IGNORECASE,
        ),
        "REGEX_ARRIVE_DAYS_LATER",
    ),
    (
        re.compile(
            r"\b(\d+)\s*(business|working)?\s*days?\s+(?:later\s+than\s+expected|later|late)\b",
            re.IGNORECASE,
        ),
        "REGEX_DAYS_LATER_THAN_EXPECTED",
    ),
    (
        re.compile(
            r"\bdelayed\s+(?:for\s+)?(\d+)\s*(business|working)?\s*days?\b",
            re.IGNORECASE,
        ),
        "REGEX_DELAYED_FOR_DAYS",
    ),
    (
        re.compile(
            r"\bpostponed\s+(?:until|by|for)?\s*(\d+)\s*(business|working)?\s*days?\b",
            re.IGNORECASE,
        ),
        "REGEX_POSTPONED_DAYS",
    ),
    (
        re.compile(
            r"\b(\d+)\s*-(?:(business|working)-)?day\s+(?:delay|postponement)\b",
            re.IGNORECASE,
        ),
        "REGEX_HYPHENATED_DAY_DELAY",
    ),
]

# 2. Negation patterns (indicates delay or disruption is NOT present or no longer active)
NEGATION_PATTERNS: Final[List[re.Pattern]] = [
    re.compile(
        r"\b(?:not|no|never|neither|without|unlikely\s+to\s+be)\s+(?:any\s+)?(?:delays?|delayed|postponed?|disruptions?|bottlenecks?|strikes?)\b",
        re.IGNORECASE,
    ),
    re.compile(
        r"\b(?:delays?|delayed|postponed?|disruptions?)\s+(?:is|are|was|were)\s+not\s+(?:expected|anticipated|occurring|foreseen)\b",
        re.IGNORECASE,
    ),
    re.compile(
        r"\bnot\s+(?:experiencing\s+any\s+)?(?:delays?|delayed|disruptions?)\b",
        re.IGNORECASE,
    ),
    re.compile(r"\bnot\s+delayed\b", re.IGNORECASE),
    re.compile(r"\bno\s+delays?\b", re.IGNORECASE),
    re.compile(r"\bwithout\s+delays?\b", re.IGNORECASE),
    re.compile(r"\bzero\s+delays?\b", re.IGNORECASE),
    re.compile(
        r"\bno\s+longer\s+(?:affecting|impacting|delaying|causing)\b",
        re.IGNORECASE,
    ),
    re.compile(
        r"\bno\s+longer\s+(?:a\s+concern|an\s+issue|a\s+problem)\b",
        re.IGNORECASE,
    ),
    re.compile(r"\b(?:is|are|was|were)\s+no\s+longer\b", re.IGNORECASE),
    re.compile(r"\bno\s+longer\b", re.IGNORECASE),
]

# 3. Resolved disruption patterns (indicates past disruption has concluded)
RESOLVED_PATTERNS: Final[List[re.Pattern]] = [
    re.compile(
        r"\b(?:congestion|strike|bottleneck|disruption|inspection|issue|delay|postponement)\s+(?:has\s+been|have\s+been|was|were|is|are)?\s*(?:resolved|cleared|concluded|settled|ended|lifted|completed)\b",
        re.IGNORECASE,
    ),
    re.compile(
        r"\b(?:resolved|cleared|settled|ended|concluded|completed|lifted)\s+(?:the\s+)?(?:congestion|strike|bottleneck|disruption|inspection|delay|issue)\b",
        re.IGNORECASE,
    ),
    re.compile(r"\bback\s+on\s+schedule\b", re.IGNORECASE),
    re.compile(r"\bresumed\s+normal\s+operations?\b", re.IGNORECASE),
    re.compile(r"\boperations?\s+(?:have\s+)?resumed\b", re.IGNORECASE),
    re.compile(r"\bcompleted\s+without\s+issues?\b", re.IGNORECASE),
    re.compile(r"\bcalled\s+off\b", re.IGNORECASE),
]

# 4. Qualitative disruption trigger patterns (without explicit delay duration)
DISRUPTION_PATTERNS: Final[List[Tuple[re.Pattern, str]]] = [
    (re.compile(r"\bport\s+congestion\b", re.IGNORECASE), "PORT_CONGESTION"),
    (re.compile(r"\bharbor\s+congestion\b", re.IGNORECASE), "HARBOR_CONGESTION"),
    (
        re.compile(r"\bcustoms\s+(?:inspection|hold|delay|clearance\s+issue|check)\b", re.IGNORECASE),
        "CUSTOMS_INSPECTION",
    ),
    (
        re.compile(r"\b(?:severe|adverse|bad)\s+weather\b", re.IGNORECASE),
        "SEVERE_WEATHER",
    ),
    (
        re.compile(r"\b(?:storm|hurricane|typhoon|blizzard|flood|tornado)\b", re.IGNORECASE),
        "WEATHER_EVENT",
    ),
    (
        re.compile(
            r"\b(?:transport|labor|dock|trucker|worker|rail)?\s*strike\b",
            re.IGNORECASE,
        ),
        "LABOR_STRIKE",
    ),
    (re.compile(r"\b(?:work\s+stoppage|walkout)\b", re.IGNORECASE), "WORK_STOPPAGE"),
    (re.compile(r"\bsupply\s+bottleneck\b", re.IGNORECASE), "SUPPLY_BOTTLENECK"),
    (re.compile(r"\bproduction\s+bottleneck\b", re.IGNORECASE), "PRODUCTION_BOTTLENECK"),
    (
        re.compile(r"\bfacility\s+(?:is\s+)?experiencing\s+(?:a\s+)?bottleneck\b", re.IGNORECASE),
        "FACILITY_BOTTLENECK",
    ),
    (
        re.compile(r"\btransport(?:ation)?\s+capacity\s+shortage\b", re.IGNORECASE),
        "TRANSPORT_CAPACITY_SHORTAGE",
    ),
    (re.compile(r"\bcapacity\s+shortage\b", re.IGNORECASE), "CAPACITY_SHORTAGE"),
    (re.compile(r"\bcontainer\s+shortage\b", re.IGNORECASE), "CONTAINER_SHORTAGE"),
    (re.compile(r"\braw\s+material\s+shortage\b", re.IGNORECASE), "RAW_MATERIAL_SHORTAGE"),
    (re.compile(r"\bcomponent\s+shortage\b", re.IGNORECASE), "COMPONENT_SHORTAGE"),
    (re.compile(r"\blogistics\s+disruptions?\b", re.IGNORECASE), "LOGISTICS_DISRUPTION"),
    (re.compile(r"\bsupply\s+chain\s+disruptions?\b", re.IGNORECASE), "SUPPLY_CHAIN_DISRUPTION"),
    (re.compile(r"\btransportation\s+disruptions?\b", re.IGNORECASE), "TRANSPORT_DISRUPTION"),
    (
        re.compile(r"\b(?:may|could|might)\s+(?:affect|disrupt|delay)\s+shipment\b", re.IGNORECASE),
        "POTENTIAL_SCHEDULE_IMPACT",
    ),
    (
        re.compile(r"\bpotential\s+(?:delays?|disruptions?)\b", re.IGNORECASE),
        "POTENTIAL_DELAY_MENTION",
    ),
    (re.compile(r"\brisk\s+of\s+delays?\b", re.IGNORECASE), "RISK_OF_DELAY"),
    (re.compile(r"\bpossible\s+delays?\b", re.IGNORECASE), "POSSIBLE_DELAY"),
    (re.compile(r"\bunforeseen\s+circumstances\b", re.IGNORECASE), "UNFORESEEN_CIRCUMSTANCES"),
    (re.compile(r"\boperational\s+difficulties\b", re.IGNORECASE), "OPERATIONAL_DIFFICULTIES"),
]

# 5. Normal status indicator patterns
NORMAL_PATTERNS: Final[List[Tuple[re.Pattern, str]]] = [
    (re.compile(r"\bon\s+schedule\b", re.IGNORECASE), "ON_SCHEDULE"),
    (re.compile(r"\bon\s+time\b", re.IGNORECASE), "ON_TIME"),
    (
        re.compile(r"\b(?:has\s+been\s+|is\s+|was\s+)?dispatched\b", re.IGNORECASE),
        "ORDER_DISPATCHED",
    ),
    (re.compile(r"\bin\s+transit\b", re.IGNORECASE), "IN_TRANSIT"),
    (re.compile(r"\b(?:has\s+been\s+|is\s+|was\s+)?shipped\b", re.IGNORECASE), "ORDER_SHIPPED"),
    (re.compile(r"\bprogressing\s+normally\b", re.IGNORECASE), "PROGRESSING_NORMALLY"),
    (re.compile(r"\boperating\s+normally\b", re.IGNORECASE), "OPERATING_NORMALLY"),
    (re.compile(r"\bnormal\s+operations?\b", re.IGNORECASE), "NORMAL_OPERATIONS"),
    (re.compile(r"\bdelivered\b", re.IGNORECASE), "ORDER_DELIVERED"),
    (re.compile(r"\bback\s+on\s+schedule\b", re.IGNORECASE), "BACK_ON_SCHEDULE"),
    (re.compile(r"\bremains\s+on\s+schedule\b", re.IGNORECASE), "REMAINS_ON_SCHEDULE"),
]

# Clause segmentation delimiter
CLAUSE_DELIMITERS: Final[re.Pattern] = re.compile(
    r";\s*|,\s*(?:but|however|although|yet|though|nevertheless|and|while|whereas)\s+|,\s*(?=(?:not|instead\s+of|rather\s+than)\b)|\b(?:but|however|instead\s+of|rather\s+than)\s+|\b(?=not\s+\d+\s*(?:business|working)?\s*days?\b)",
    re.IGNORECASE,
)


def split_into_sentences(text: str) -> List[str]:
    """Split unstructured message into distinct sentences preserving clause boundaries."""
    raw_sentences = re.split(r"(?<=[.!?])\s+|\n+", text.strip())
    sentences = [s.strip() for s in raw_sentences if s.strip()]
    return sentences if sentences else [text.strip()]


def split_into_clauses(sentence: str) -> List[str]:
    """Split a sentence into semantic clauses along conjunctions and punctuation delimiters."""
    clauses = [c.strip() for c in CLAUSE_DELIMITERS.split(sentence) if c.strip()]
    return clauses if clauses else [sentence.strip()]


def is_clause_negated(clause: str) -> bool:
    """Check if the specific clause contains an explicit negation operator."""
    return any(p.search(clause) for p in NEGATION_PATTERNS) or bool(
        re.search(r"\b(?:not|no|never|neither|without)\b", clause, re.IGNORECASE)
    )


def is_clause_resolved(clause: str) -> bool:
    """Check if the specific clause describes a resolved or concluded event."""
    return any(p.search(clause) for p in RESOLVED_PATTERNS) or bool(
        re.search(r"\bno\s+longer\b", clause, re.IGNORECASE)
    )


class SupplierMessageParser:
    """Deterministic regex and keyword parser for supplier logistics correspondence."""

    def __init__(self) -> None:
        pass

    def parse(self, text: str) -> ParsedMessageResult:
        """Parse raw supplier message into structured risk components.

        Precedence Rules:
        1. Confirmed delay in an unnegated clause -> CONFIRMED_DELAY
        2. Potential disruption in an unnegated, unresolved clause -> POTENTIAL_DISRUPTION
        3. Normal status keywords, or resolved/negated disruption statements -> NORMAL_STATUS
        4. Unknown / ambiguous text with no triggers -> UNCLASSIFIED (reported_delay_days=None)

        Parameters
        ----------
        text : str
            Raw textual message received from supplier.

        Returns
        -------
        ParsedMessageResult
            Structured extraction including status, delay duration, evidence, and rule.
        """
        if not text or not text.strip():
            return ParsedMessageResult(
                raw_text="",
                status=RiskStatus.UNCLASSIFIED,
                reported_delay_days=None,
                is_delay_confirmed=False,
                evidence_sentence="[EMPTY_MESSAGE]",
                confidence_score=0.0,
                match_rule="EMPTY_MESSAGE_UNCLASSIFIED",
                is_business_days=False,
                explanation="Empty or whitespace-only message; classified as UNCLASSIFIED.",
            )

        cleaned_text = text.strip()
        sentences = split_into_sentences(cleaned_text)

        # ---------------------------------------------------------------------
        # Precedence 1: Check for Confirmed Delay (Explicit positive duration in unnegated clause)
        # e.g., "No disruption is expected, but shipment is delayed by 3 days."
        # Clause 1: "No disruption is expected" (negated disruption)
        # Clause 2: "shipment is delayed by 3 days." (unnegated confirmed delay!)
        # ---------------------------------------------------------------------
        for sent in sentences:
            clauses = split_into_clauses(sent)
            for clause in clauses:
                # Check if THIS clause is negated
                # e.g. "The order is not delayed by 3 days" -> negated in this clause!
                clause_negated = is_clause_negated(clause)
                if clause_negated:
                    continue

                for pattern, rule_id in CONFIRMED_DELAY_PATTERNS:
                    match = pattern.search(clause)
                    if match:
                        raw_days_str = match.group(1)
                        try:
                            delay_val = int(raw_days_str)
                        except ValueError:
                            continue

                        if delay_val <= 0:
                            continue

                        qualifier = (match.group(2) or "").lower()
                        is_biz = (
                            qualifier in ("business", "working")
                            or "working day" in clause.lower()
                            or "business day" in clause.lower()
                        )

                        explanation = (
                            f"Explicit confirmed delay of {delay_val} {'working ' if is_biz else ''}days "
                            f"detected in clause via rule '{rule_id}'."
                        )

                        return ParsedMessageResult(
                            raw_text=cleaned_text,
                            status=RiskStatus.CONFIRMED_DELAY,
                            reported_delay_days=delay_val,
                            is_delay_confirmed=True,
                            evidence_sentence=sent,
                            confidence_score=1.0,
                            match_rule=rule_id,
                            is_business_days=is_biz,
                            explanation=explanation,
                        )

        # ---------------------------------------------------------------------
        # Precedence 2: Check for Potential Disruption Warnings (Unnegated & Unresolved)
        # e.g., "Port congestion may affect shipment schedules."
        # If clause contains "is no longer affecting" or "resolved", it is NOT a disruption!
        # ---------------------------------------------------------------------
        for sent in sentences:
            clauses = split_into_clauses(sent)
            for clause in clauses:
                if is_clause_negated(clause) or is_clause_resolved(clause):
                    continue

                for pattern, rule_id in DISRUPTION_PATTERNS:
                    if pattern.search(clause):
                        return ParsedMessageResult(
                            raw_text=cleaned_text,
                            status=RiskStatus.POTENTIAL_DISRUPTION,
                            reported_delay_days=None,
                            is_delay_confirmed=False,
                            evidence_sentence=sent,
                            confidence_score=0.95,
                            match_rule=f"TRIGGER_{rule_id}",
                            is_business_days=False,
                            explanation=(
                                f"Qualitative disruption warning '{rule_id}' detected without confirmed "
                                f"delay duration. Assigned POTENTIAL_DISRUPTION with reported_delay_days=None."
                            ),
                        )

        # ---------------------------------------------------------------------
        # Precedence 3: Check for Normal Status Indicators or Resolved/Negated Statements
        # e.g., "Shipment is not delayed, and delivery remains on schedule."
        # e.g., "Port congestion is no longer affecting shipments."
        # ---------------------------------------------------------------------
        for sent in sentences:
            clauses = split_into_clauses(sent)
            for clause in clauses:
                # 3a. Explicit normal patterns
                for pattern, rule_id in NORMAL_PATTERNS:
                    if pattern.search(clause):
                        return ParsedMessageResult(
                            raw_text=cleaned_text,
                            status=RiskStatus.NORMAL_STATUS,
                            reported_delay_days=0,
                            is_delay_confirmed=False,
                            evidence_sentence=sent,
                            confidence_score=1.0,
                            match_rule=f"NORMAL_{rule_id}",
                            is_business_days=False,
                            explanation=f"Normal operational progress confirmed via keyword '{rule_id}'.",
                        )

                # 3b. Resolved disruption statements
                if is_clause_resolved(clause):
                    return ParsedMessageResult(
                        raw_text=cleaned_text,
                        status=RiskStatus.NORMAL_STATUS,
                        reported_delay_days=0,
                        is_delay_confirmed=False,
                        evidence_sentence=sent,
                        confidence_score=0.95,
                        match_rule="RULE_DISRUPTION_RESOLVED",
                        is_business_days=False,
                        explanation="Disruption was explicitly reported as resolved/completed; classified as NORMAL_STATUS.",
                    )

                # 3c. Explicit negation of delays/disruptions
                if is_clause_negated(clause):
                    return ParsedMessageResult(
                        raw_text=cleaned_text,
                        status=RiskStatus.NORMAL_STATUS,
                        reported_delay_days=0,
                        is_delay_confirmed=False,
                        evidence_sentence=sent,
                        confidence_score=0.95,
                        match_rule="RULE_DELAY_NEGATED",
                        is_business_days=False,
                        explanation="Statement explicitly negated delay/disruption; classified as NORMAL_STATUS.",
                    )

        # ---------------------------------------------------------------------
        # Precedence 4: Unknown / Ambiguous Message -> UNCLASSIFIED
        # Adheres strictly to Prompt 5.1 Section 1:
        # Do not automatically classify messages with no recognized indicators as NORMAL_STATUS.
        # ---------------------------------------------------------------------
        return ParsedMessageResult(
            raw_text=cleaned_text,
            status=RiskStatus.UNCLASSIFIED,
            reported_delay_days=None,
            is_delay_confirmed=False,
            evidence_sentence=sentences[0],
            confidence_score=0.0,
            match_rule="FALLBACK_UNCLASSIFIED",
            is_business_days=False,
            explanation=(
                "No delay, disruption, or normal keyword triggers detected. "
                "Classified as UNCLASSIFIED to prevent downstream inventory decisions "
                "from assuming zero supplier risk."
            ),
        )


def parse_supplier_message(text: str) -> ParsedMessageResult:
    """Convenience functional wrapper for SupplierMessageParser."""
    parser = SupplierMessageParser()
    return parser.parse(text)


if __name__ == "__main__":
    import argparse

    cli_parser = argparse.ArgumentParser(description="Parse supplier logistics message for delivery risk.")
    cli_parser.add_argument(
        "--text",
        type=str,
        default="Notice: Shipment delayed by 3 days due to carrier rescheduling.",
        help="Supplier message text to parse",
    )
    args = cli_parser.parse_args()

    result = parse_supplier_message(args.text)
    print("\n--- Parsed Supplier Risk Signal ---")
    print(f"Status:               {result.status.value}")
    print(f"Reported Delay Days:  {result.reported_delay_days}")
    print(f"Is Delay Confirmed:   {result.is_delay_confirmed}")
    print(f"Evidence Sentence:    '{result.evidence_sentence}'")
    print(f"Confidence Score:     {result.confidence_score}")
    print(f"Matched Rule:         {result.match_rule}")
    print(f"Explanation:          {result.explanation}\n")
