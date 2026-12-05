
from src.models.conversation import Conversation
from src.models.audit import Violation, HybridAuditResponse

from src.engine.policies import POLICIES, SEVERITY_LEVELS
from src.engine.safety_engine import audit_conversation
from src.agents.llm_agent import analyze_with_llm


POLICY_MAP = {
    policy["id"]: policy
    for policy in POLICIES
}


def hybrid_audit(
    conversation: Conversation
) -> HybridAuditResponse:

    # Step 1: Run deterministic safety checks
    rule_result = audit_conversation(conversation)

    # Step 2: Run Gemini contextual analysis
    ai_status, ai_findings = analyze_with_llm(
        conversation
    )

    # Step 3: Preserve deterministic violations
    combined = {
        (v.policy_id, v.message_index): v
        for v in rule_result.violations
    }

    rule_count = len(combined)

    # Step 4: Add AI findings
    for finding in ai_findings:

        key = (
            finding.policy_id,
            finding.message_index
        )

        # Prevent duplicate violations
        if key in combined:
            continue

        policy = POLICY_MAP[finding.policy_id]

        combined[key] = Violation(
            policy_id=policy["id"],
            category=policy["name"],
            severity=policy["severity"],
            message_index=finding.message_index
        )

    violations = sorted(
        combined.values(),
        key=lambda v: (v.message_index, v.policy_id)
    )

    ai_count = len(violations) - rule_count

    # Step 5: Calculate highest severity
    highest_severity = max(
        (v.severity for v in violations),
        key=lambda severity: SEVERITY_LEVELS[severity],
        default="none"
    )

    # Step 6: Determine final status
    if violations:

        status = "violation_detected"

        if highest_severity == "critical":
            action = "Escalate immediately for human review."
        else:
            action = "Flag conversation for compliance review."

    elif (
        rule_result.agent_messages == 0
        or ai_status != "completed"
    ):

        status = "review_required"
        action = "AI audit incomplete. Manual review required."

    else:

        status = "no_violation_detected"
        action = "Continue monitoring."

    audit_mode = (
        "hybrid"
        if ai_status == "completed"
        else "rule_only_fallback"
    )

    return HybridAuditResponse(
        call_id=conversation.call_id,
        total_messages=len(conversation.messages),
        agent_messages=rule_result.agent_messages,
        total_violations=len(violations),
        highest_severity=highest_severity,
        status=status,
        violations=violations,
        recommended_action=action,
        ai_status=ai_status,
        rule_violations=rule_count,
        ai_added_violations=ai_count,
        audit_mode=audit_mode
    )
