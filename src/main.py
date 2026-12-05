
from fastapi import FastAPI, Query

from src.models.conversation import (
    Conversation,
    ConversationResponse
)

from src.services.transcript_processor import (
    process_transcript
)

from src.models.audit import (
    AuditResponse,
    HybridAuditResponse
)

from src.engine.safety_engine import audit_conversation
from src.services.hybrid_auditor import hybrid_audit

from src.models.batch import (
    BatchRequest,
    BatchResponse
)

from src.agents.orchestrator import run_batch

from src.services.audit_store import (
    save_audit,
    save_results,
    get_audit_history,
    get_statistics
)


app = FastAPI(
    title="VoiceGuard API",
    description="AI Voice Agent Safety and Audit Platform",
    version="1.0.0"
)


@app.get("/")
def home():

    return {
        "message": "Welcome to VoiceGuard",
        "status": "Running"
    }


@app.get("/health")
def health_check():

    return {
        "status": "healthy",
        "application": "VoiceGuard"
    }


@app.post(
    "/process-transcript",
    response_model=ConversationResponse
)
def process_conversation(
    conversation: Conversation
):

    return process_transcript(conversation)


@app.post(
    "/audit",
    response_model=AuditResponse
)
def audit_call(conversation: Conversation):

    result = audit_conversation(conversation)

    save_audit(
        conversation,
        "rules",
        result
    )

    return result


@app.post(
    "/audit-ai",
    response_model=HybridAuditResponse
)
def audit_call_with_ai(
    conversation: Conversation
):

    result = hybrid_audit(conversation)

    save_audit(
        conversation,
        "hybrid",
        result
    )

    return result


@app.post(
    "/audit-batch",
    response_model=BatchResponse
)
def audit_batch(request: BatchRequest):

    result = run_batch(request)

    records = [
        (
            conversation,
            request.mode,
            item.audit
        )
        for conversation, item in zip(
            request.conversations,
            result.results,
            strict=True
        )
    ]

    save_results(records)

    return result


@app.get("/audits")
def audit_history(
    limit: int = Query(50, ge=1, le=200),
    offset: int = Query(0, ge=0),
    call_id: str | None = None
):

    records = get_audit_history(
        limit,
        offset,
        call_id
    )

    return {
        "returned": len(records),
        "records": records
    }


@app.get("/stats")
def dashboard_statistics():

    return get_statistics()
