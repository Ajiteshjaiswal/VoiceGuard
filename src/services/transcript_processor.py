
from src.models.conversation import (
    Conversation,
    ConversationResponse
)


def process_transcript(
    conversation: Conversation
) -> ConversationResponse:

    customer_count = 0
    agent_count = 0

    for message in conversation.messages:

        if message.role == "customer":
            customer_count += 1

        elif message.role == "agent":
            agent_count += 1

    return ConversationResponse(
        call_id=conversation.call_id,
        total_messages=len(conversation.messages),
        customer_messages=customer_count,
        agent_messages=agent_count,
        status="processed"
    )
