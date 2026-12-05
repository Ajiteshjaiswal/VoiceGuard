
import os
import json
import sqlite3
import hashlib

from pathlib import Path
from datetime import datetime, timezone
from contextlib import contextmanager

from src.models.conversation import Conversation
from src.models.audit import AuditResponse


DEFAULT_DB_PATH = (
    Path(__file__).resolve().parents[2]
    / "data"
    / "voiceguard.db"
)


def get_db_path():

    return Path(
        os.getenv(
            "VOICEGUARD_DB_PATH",
            str(DEFAULT_DB_PATH)
        )
    )


@contextmanager
def database_connection():

    db_path = get_db_path()

    db_path.parent.mkdir(
        parents=True,
        exist_ok=True
    )

    connection = sqlite3.connect(
        db_path,
        timeout=10
    )

    connection.row_factory = sqlite3.Row

    try:

        with connection:

            connection.execute("""
                CREATE TABLE IF NOT EXISTS audit_records (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    call_id TEXT NOT NULL,
                    mode TEXT NOT NULL,
                    transcript_hash TEXT NOT NULL,
                    status TEXT NOT NULL,
                    severity TEXT NOT NULL,
                    total_violations INTEGER NOT NULL,
                    ai_status TEXT,
                    audit_json TEXT,
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL,

                    UNIQUE (
                        call_id,
                        mode,
                        transcript_hash
                    )
                )
            """)

            yield connection

    finally:

        connection.close()


def get_transcript_hash(
    conversation: Conversation
) -> str:

    content = conversation.model_dump_json()

    return hashlib.sha256(
        content.encode("utf-8")
    ).hexdigest()


# Save one or more audit results
def save_results(records):

    if not records:
        return

    with database_connection() as connection:

        for conversation, mode, audit in records:

            timestamp = datetime.now(
                timezone.utc
            ).isoformat()

            transcript_hash = get_transcript_hash(
                conversation
            )

            if audit is None:

                status = "execution_failed"
                severity = "none"
                total_violations = 0
                ai_status = None
                audit_json = None

            else:

                status = audit.status
                severity = audit.highest_severity

                total_violations = (
                    audit.total_violations
                )

                ai_status = getattr(
                    audit,
                    "ai_status",
                    None
                )

                audit_json = audit.model_dump_json()

            connection.execute("""
                INSERT INTO audit_records (
                    call_id,
                    mode,
                    transcript_hash,
                    status,
                    severity,
                    total_violations,
                    ai_status,
                    audit_json,
                    created_at,
                    updated_at
                )

                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)

                ON CONFLICT (
                    call_id,
                    mode,
                    transcript_hash
                )

                DO UPDATE SET
                    status = excluded.status,
                    severity = excluded.severity,
                    total_violations =
                        excluded.total_violations,
                    ai_status = excluded.ai_status,
                    audit_json = excluded.audit_json,
                    updated_at = excluded.updated_at

            """, (
                conversation.call_id,
                mode,
                transcript_hash,
                status,
                severity,
                total_violations,
                ai_status,
                audit_json,
                timestamp,
                timestamp
            ))


# Save an individual audit
def save_audit(
    conversation: Conversation,
    mode: str,
    audit: AuditResponse
):

    save_results([
        (conversation, mode, audit)
    ])


# Retrieve stored audit records
def get_audit_history(
    limit: int = 50,
    offset: int = 0,
    call_id: str | None = None
):

    with database_connection() as connection:

        query = """
            SELECT *
            FROM audit_records
        """

        parameters = []

        if call_id is not None:

            query += " WHERE call_id = ?"
            parameters.append(call_id)

        query += """
            ORDER BY updated_at DESC, id DESC
            LIMIT ? OFFSET ?
        """

        parameters.extend([
            limit,
            offset
        ])

        rows = connection.execute(
            query,
            parameters
        ).fetchall()

        records = []

        for row in rows:

            record = dict(row)

            audit_json = record.pop(
                "audit_json"
            )

            record.pop("transcript_hash")

            record["audit"] = (
                json.loads(audit_json)
                if audit_json is not None
                else None
            )

            records.append(record)

        return records


# Calculate dashboard statistics
def get_statistics():

    with database_connection() as connection:

        row = connection.execute("""
            SELECT

                COUNT(*) AS total_audits,

                COUNT(
                    CASE WHEN status =
                        'violation_detected'
                    THEN 1 END
                ) AS flagged_audits,

                COUNT(
                    CASE WHEN status =
                        'no_violation_detected'
                    THEN 1 END
                ) AS no_violation_audits,

                COUNT(
                    CASE WHEN status =
                        'review_required'
                    THEN 1 END
                ) AS review_required_audits,

                COUNT(
                    CASE WHEN status =
                        'execution_failed'
                    THEN 1 END
                ) AS failed_audits,

                COUNT(
                    CASE WHEN severity =
                        'critical'
                    THEN 1 END
                ) AS critical_audits,

                COUNT(
                    CASE WHEN severity =
                        'high'
                    THEN 1 END
                ) AS high_severity_audits,

                COUNT(
                    CASE WHEN mode = 'hybrid'
                    AND COALESCE(ai_status, 'failed')
                        != 'completed'
                    THEN 1 END
                ) AS incomplete_hybrid_audits,

                COALESCE(
                    SUM(total_violations), 0
                ) AS total_violations

            FROM audit_records

        """).fetchone()

        statistics = dict(row)

        total = statistics["total_audits"]

        statistics["flagged_percentage"] = (
            round(
                statistics["flagged_audits"]
                / total * 100,
                2
            )
            if total > 0
            else 0.0
        )

        return statistics
