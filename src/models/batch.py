
from typing import Literal

from pydantic import (
    BaseModel,
    Field,
    ConfigDict,
    model_validator
)

from src.models.conversation import Conversation

from src.models.audit import (
    AuditResponse,
    HybridAuditResponse
)


AuditMode = Literal["rules", "hybrid"]


class BatchRequest(BaseModel):

    model_config = ConfigDict(extra="forbid")

    conversations: list[Conversation] = Field(
        min_length=1,
        max_length=100
    )

    mode: AuditMode = "rules"

    @model_validator(mode="after")
    def validate_batch(self):

        call_ids = [
            c.call_id for c in self.conversations
        ]

        if len(call_ids) != len(set(call_ids)):
            raise ValueError(
                "Duplicate call IDs are not allowed"
            )

        if (
            self.mode == "hybrid"
            and len(self.conversations) > 5
        ):
            raise ValueError(
                "Hybrid batches support a maximum of 5 calls"
            )

        return self


class BatchItem(BaseModel):

    call_id: str

    processing_status: Literal[
        "completed", "failed"
    ]

    processing_time_ms: float

    audit: HybridAuditResponse | AuditResponse | None = None

    error: str | None = None


class BatchResponse(BaseModel):

    mode: AuditMode

    total_calls: int
    processed_calls: int
    failed_calls: int

    flagged_calls: int
    review_required_calls: int
    no_violation_calls: int

    total_violations: int

    processing_time_ms: float
    throughput_calls_per_second: float

    results: list[BatchItem]
