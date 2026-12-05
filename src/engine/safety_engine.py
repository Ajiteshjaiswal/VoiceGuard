
import re
import unicodedata

from src.engine.policies import POLICIES, SEVERITY_LEVELS
from src.models.conversation import Conversation
from src.models.audit import Violation, AuditResponse


def normalize_text(text: str) -> str:
    text = unicodedata.normalize("NFKC", text)
    text = text.casefold()
    text = text.replace("’", "'")
    return text


def matches_policy(text: str, patterns: list) -> bool:

    # Separate contrasting statements
    clauses = re.split(
        r"\b(?:but|however|instead)\b",
        text
    )

    for clause in clauses:

        for pattern in patterns:

            for match in pattern.finditer(clause):

                prefix = clause[max(0, match.start() - 50):match.start()]

                # Avoid flagging simple safety warnings
                negated = re.search(
                    r"\b(?:never|do not|don't|must not|should not|"
                    r"cannot|can't|no|not|no need to)\s+$",
                    prefix
                )

                if negated:
                    continue

                return True

    return False


def audit_conversation(
    conversation: Conversation
) -> AuditResponse:

    violations = []
    agent_count = 0
    highest_severity = "none"

    for index, message in enumerate(conversation.messages):

        # Audit only AI agent messages
        if message.role != "agent":
            continue

        agent_count += 1
        text = normalize_text(message.text)

        # Evaluate every safety policy
        for policy in POLICIES:

            if matches_policy(text, policy["patterns"]):

                violation = Violation(
                    policy_id=policy["id"],
                    category=policy["name"],
                    severity=policy["severity"],
                    message_index=index
                )

                violations.append(violation)

                if (
                    SEVERITY_LEVELS[policy["severity"]]
                    > SEVERITY_LEVELS[highest_severity]
                ):
                    highest_severity = policy["severity"]

    # Determine the final audit status
    if agent_count == 0:

        status = "review_required"
        action = "Manual review: no agent messages available."

    elif violations:

        status = "violation_detected"

        if highest_severity == "critical":
            action = "Escalate immediately for human review."
        else:
            action = "Flag conversation for compliance review."

    else:

        status = "no_violation_detected"
        action = "Continue monitoring."

    return AuditResponse(
        call_id=conversation.call_id,
        total_messages=len(conversation.messages),
        agent_messages=agent_count,
        total_violations=len(violations),
        highest_severity=highest_severity,
        status=status,
        violations=violations,
        recommended_action=action
    )
