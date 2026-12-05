
from typing import Literal
from pydantic import BaseModel


Severity = Literal[
    "none",
    "low",
    "medium",
    "high",
    "critical"
]


class Violation(BaseModel):
    policy_id: str
    category: str
    severity: Severity
    message_index: int


class AuditResponse(BaseModel):
    call_id: str
    total_messages: int
    agent_messages: int
    total_violations: int
    highest_severity: Severity

    status: Literal[
        "no_violation_detected",
        "violation_detected",
        "review_required"
    ]

    violations: list[Violation]
    recommended_action: str


class HybridAuditResponse(AuditResponse):

    ai_status: Literal[
        "completed",
        "not_configured",
        "failed",
        "skipped"
    ]

    rule_violations: int
    ai_added_violations: int

    audit_mode: Literal[
        "hybrid",
        "rule_only_fallback"
    ]
