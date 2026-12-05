
import logging

from time import perf_counter
from functools import partial
from concurrent.futures import ThreadPoolExecutor

from src.models.conversation import Conversation

from src.models.batch import (
    AuditMode,
    BatchRequest,
    BatchItem,
    BatchResponse
)

from src.engine.safety_engine import audit_conversation
from src.services.hybrid_auditor import hybrid_audit


logger = logging.getLogger(__name__)

MAX_WORKERS = 4


# Process one individual conversation
def process_single_call(
    conversation: Conversation,
    mode: AuditMode
) -> BatchItem:

    start_time = perf_counter()

    try:

        if mode == "hybrid":

            result = hybrid_audit(conversation)

        else:

            result = audit_conversation(conversation)

        elapsed = (
            perf_counter() - start_time
        ) * 1000

        return BatchItem(
            call_id=conversation.call_id,
            processing_status="completed",
            processing_time_ms=round(elapsed, 3),
            audit=result
        )

    except Exception as error:

        logger.error(
            "Audit execution failed: %s",
            type(error).__name__
        )

        elapsed = (
            perf_counter() - start_time
        ) * 1000

        return BatchItem(
            call_id=conversation.call_id,
            processing_status="failed",
            processing_time_ms=round(elapsed, 3),
            error="audit_execution_failed"
        )


# Coordinate concurrent batch processing
def run_batch(
    request: BatchRequest
) -> BatchResponse:

    start_time = perf_counter()

    total_calls = len(request.conversations)

    workers = min(MAX_WORKERS, total_calls)

    worker_function = partial(
        process_single_call,
        mode=request.mode
    )

    # Execute multiple audit tasks concurrently
    with ThreadPoolExecutor(
        max_workers=workers
    ) as executor:

        results = list(
            executor.map(
                worker_function,
                request.conversations
            )
        )

    completed_audits = [
        item.audit
        for item in results
        if item.audit is not None
    ]

    processed_calls = len(completed_audits)

    failed_calls = total_calls - processed_calls

    flagged_calls = sum(
        audit.status == "violation_detected"
        for audit in completed_audits
    )

    review_required_calls = sum(
        audit.status == "review_required"
        for audit in completed_audits
    )

    no_violation_calls = sum(
        audit.status == "no_violation_detected"
        for audit in completed_audits
    )

    total_violations = sum(
        audit.total_violations
        for audit in completed_audits
    )

    elapsed_seconds = (
        perf_counter() - start_time
    )

    throughput = (
        processed_calls / elapsed_seconds
        if elapsed_seconds > 0
        else 0
    )

    return BatchResponse(
        mode=request.mode,
        total_calls=total_calls,
        processed_calls=processed_calls,
        failed_calls=failed_calls,
        flagged_calls=flagged_calls,
        review_required_calls=review_required_calls,
        no_violation_calls=no_violation_calls,
        total_violations=total_violations,
        processing_time_ms=round(
            elapsed_seconds * 1000, 3
        ),
        throughput_calls_per_second=round(
            throughput, 2
        ),
        results=results
    )
