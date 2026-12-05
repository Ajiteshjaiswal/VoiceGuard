
import os
import time
from collections import deque
from threading import Lock

from fastapi import FastAPI, Query, HTTPException
from starlette.responses import JSONResponse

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


# Public demo controls apply only when explicitly enabled in the environment.
PUBLIC_MAX_BATCH = 5
PUBLIC_MAX_MESSAGES = 20
PUBLIC_MAX_TEXT = 1000
PUBLIC_MAX_BODY = 1024 * 1024
PUBLIC_MAX_REQUESTS = 30
_public_requests = deque()
_public_lock = Lock()


def public_demo_enabled():
    return os.getenv("VOICEGUARD_PUBLIC_DEMO") == "1"


def allow_public_write():
    with _public_lock:
        now = time.monotonic()
        while _public_requests and now - _public_requests[0] >= 60:
            _public_requests.popleft()
        if len(_public_requests) >= PUBLIC_MAX_REQUESTS:
            return False
        _public_requests.append(now)
        return True


class PublicDemoMiddleware:
    """Bound public POST traffic before FastAPI parses the request body."""

    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        if (scope["type"] != "http" or not public_demo_enabled()
                or scope["method"] != "POST"):
            await self.app(scope, receive, send)
            return

        if not allow_public_write():
            response = JSONResponse(
                {"detail": "Public demo request limit reached."},
                status_code=429, headers={"Retry-After": "60"}
            )
            await response(scope, receive, send)
            return

        body = bytearray()
        while True:
            message = await receive()
            if message["type"] == "http.disconnect":
                return
            chunk = message.get("body", b"")
            if len(body) + len(chunk) > PUBLIC_MAX_BODY:
                response = JSONResponse(
                    {"detail": "Public demo request body exceeds 1 MiB."},
                    status_code=413
                )
                await response(scope, receive, send)
                return
            body.extend(chunk)
            if not message.get("more_body", False):
                break

        delivered = False

        async def replay_body():
            nonlocal delivered
            if not delivered:
                delivered = True
                return {"type": "http.request", "body": bytes(body),
                        "more_body": False}
            return await receive()

        await self.app(scope, replay_body, send)


app.add_middleware(PublicDemoMiddleware)


def enforce_public_conversation(conversation: Conversation):
    if not public_demo_enabled():
        return
    if len(conversation.messages) > PUBLIC_MAX_MESSAGES:
        raise HTTPException(422, "Public demo allows at most 20 messages per call.")
    if any(len(message.text) > PUBLIC_MAX_TEXT for message in conversation.messages):
        raise HTTPException(422, "Public demo allows at most 1000 characters per message.")


def enforce_public_mode(mode):
    if public_demo_enabled() and mode != "rules":
        raise HTTPException(403, "Hybrid auditing is disabled in the public demo.")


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

    enforce_public_conversation(conversation)
    return process_transcript(conversation)


@app.post(
    "/audit",
    response_model=AuditResponse
)
def audit_call(conversation: Conversation):

    enforce_public_conversation(conversation)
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

    enforce_public_mode("hybrid")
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

    enforce_public_mode(request.mode)
    if public_demo_enabled():
        if len(request.conversations) > PUBLIC_MAX_BATCH:
            raise HTTPException(422, "Public demo allows at most 5 calls per batch.")
        for conversation in request.conversations:
            enforce_public_conversation(conversation)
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
