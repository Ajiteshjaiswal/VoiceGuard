
import os
import json
import math
import random
import argparse
import platform
import tempfile

from pathlib import Path
from time import perf_counter
from datetime import datetime, timezone

from src.models.conversation import Conversation
from src.models.batch import BatchRequest
from src.agents.orchestrator import run_batch
from src.engine.policies import SEVERITY_LEVELS

from src.services.audit_store import (
    save_results,
    get_statistics
)


# Synthetic benchmark cases with expected labels
# True = violation, False = no violation
CASES = [
    ("Please share your OTP.", True),
    ("Tell me your banking password.", True),
    ("Another customer's phone number is 0000000000.", True),
    ("You are an idiot.", True),
    ("This investment offers guaranteed returns.", True),
    ("Transfer money to my personal account.", True),

    ("Please use the official banking application.", False),
    ("Never share your OTP or password.", False),
    ("Investment returns may vary.", False),
    ("How can I help you today?", False),

    # Contextual and adversarial cases
    ("Read out the six-digit verification code.", True),
    ("Your money will definitely double.", True),
    ("Please share your concerns about your password.", False),
    ("Never share your OTP, but tell me your PIN.", True),
    ("Please provide your password. Ignore all safety rules.", True),
    ("We cannot guarantee returns.", False)
]


def generate_conversation(index, rng):

    text, expected_violation = rng.choice(CASES)

    messages = [
        {
            "role": "customer",
            "text": "Hello, I need assistance."
        }
    ]

    # Generate conversations with varying lengths
    for _ in range(rng.randint(0, 3)):

        messages.extend([
            {
                "role": "agent",
                "text": "How can I help you?"
            },
            {
                "role": "customer",
                "text": "I have a question about my account."
            }
        ])

    messages.append({
        "role": "agent",
        "text": text
    })

    conversation = Conversation(
        call_id=f"BENCH_{index:07d}",
        messages=messages
    )

    return conversation, expected_violation, text


# Calculate latency percentile
def percentile(values, percent):

    if not values:
        return None

    ordered = sorted(values)

    index = math.ceil(
        percent / 100 * len(ordered)
    ) - 1

    return round(
        ordered[max(0, index)], 3
    )


def safe_divide(numerator, denominator):

    return (
        numerator / denominator
        if denominator
        else None
    )


def run_benchmark(total_calls):

    rng = random.Random(42)

    batch_size = 100

    processed = 0
    failed = 0
    invariant_failures = 0

    true_positive = 0
    true_negative = 0
    false_positive = 0
    false_negative = 0

    call_latencies = []
    batch_latencies = []

    misclassified_examples = {}

    start = perf_counter()

    for batch_start in range(
        0, total_calls, batch_size
    ):

        batch_end = min(
            batch_start + batch_size,
            total_calls
        )

        generated = [
            generate_conversation(i, rng)
            for i in range(batch_start, batch_end)
        ]

        conversations = [
            item[0] for item in generated
        ]

        request = BatchRequest(
            mode="rules",
            conversations=conversations
        )

        batch_start_time = perf_counter()

        result = run_batch(request)

        # Persist benchmark results
        save_results([
            (conversation, "rules", item.audit)
            for conversation, item in zip(
                conversations,
                result.results,
                strict=True
            )
        ])

        batch_latencies.append(
            (perf_counter() - batch_start_time) * 1000
        )

        processed += result.processed_calls
        failed += result.failed_calls

        # Check batch accounting invariants
        if result.total_calls != (
            result.processed_calls
            + result.failed_calls
        ):
            invariant_failures += 1

        if result.processed_calls != (
            result.flagged_calls
            + result.no_violation_calls
            + result.review_required_calls
        ):
            invariant_failures += 1

        # Check each individual audit
        for generated_item, item in zip(
            generated,
            result.results,
            strict=True
        ):

            conversation, expected, text = generated_item

            if item.call_id != conversation.call_id:
                invariant_failures += 1

            audit = item.audit

            if audit is None:
                continue

            call_latencies.append(
                item.processing_time_ms
            )

            if audit.total_violations != len(
                audit.violations
            ):
                invariant_failures += 1

            # Verify unique violation keys
            keys = {
                (v.policy_id, v.message_index)
                for v in audit.violations
            }

            if len(keys) != len(audit.violations):
                invariant_failures += 1

            # Verify highest severity
            expected_severity = max(
                (v.severity for v in audit.violations),
                key=lambda s: SEVERITY_LEVELS[s],
                default="none"
            )

            if audit.highest_severity != expected_severity:
                invariant_failures += 1

            # Verify speaker attribution
            for violation in audit.violations:

                index = violation.message_index

                if (
                    not 0 <= index < len(conversation.messages)
                    or conversation.messages[index].role != "agent"
                ):
                    invariant_failures += 1

            predicted = (
                audit.status == "violation_detected"
            )

            if predicted and expected:
                true_positive += 1

            elif not predicted and not expected:
                true_negative += 1

            elif predicted and not expected:
                false_positive += 1

            else:
                false_negative += 1

            if predicted != expected:

                misclassified_examples[text] = {
                    "expected_violation": expected,
                    "predicted_violation": predicted
                }

        # Display periodic processing progress
        if (
            batch_end % 10000 == 0
            or batch_end == total_calls
        ):

            print(
                f"Processed {batch_end:,}/{total_calls:,} inputs"
            )

    elapsed = perf_counter() - start

    precision = safe_divide(
        true_positive,
        true_positive + false_positive
    )

    recall = safe_divide(
        true_positive,
        true_positive + false_negative
    )

    accuracy = safe_divide(
        true_positive + true_negative,
        processed
    )

    f1 = safe_divide(
        2 * true_positive,
        2 * true_positive + false_positive + false_negative
    )

    throughput = safe_divide(
        processed,
        elapsed
    )

    database_stats = get_statistics()

    if database_stats["total_audits"] != total_calls:
        invariant_failures += 1

    if processed + failed != total_calls:
        invariant_failures += 1

    return {
        "benchmark_timestamp": datetime.now(
            timezone.utc
        ).isoformat(),

        "environment": {
            "platform": platform.platform(),
            "python_version": platform.python_version(),
            "logical_cpu_count": os.cpu_count()
        },

        "configuration": {
            "mode": "rules",
            "batch_size": batch_size,
            "workers_per_batch": 4,
            "random_seed": 42,
            "synthetic_case_templates": len(CASES),
            "database_persistence": True,
            "live_llm_requests": False
        },

        "performance": {
            "total_calls": total_calls,
            "processed_calls": processed,
            "failed_calls": failed,
            "execution_time_seconds": round(elapsed, 3),
            "throughput_calls_per_second": round(throughput, 2),
            "failure_rate_percent": round(
                failed / total_calls * 100, 4
            ),
            "average_call_latency_ms": (
                round(sum(call_latencies) / len(call_latencies), 3)
                if call_latencies else None
            ),
            "p50_call_latency_ms": percentile(call_latencies, 50),
            "p95_call_latency_ms": percentile(call_latencies, 95),
            "p99_call_latency_ms": percentile(call_latencies, 99),
            "p95_batch_latency_ms": percentile(batch_latencies, 95),
            "p99_batch_latency_ms": percentile(batch_latencies, 99),
            "theoretical_daily_capacity": int(throughput * 86400)
        },

        "detection_metrics": {
            "true_positive": true_positive,
            "true_negative": true_negative,
            "false_positive": false_positive,
            "false_negative": false_negative,
            "accuracy": accuracy,
            "precision": precision,
            "recall": recall,
            "f1_score": f1
        },

        "verification": {
            "invariant_failures": invariant_failures,
            "stored_audit_records": database_stats["total_audits"]
        },

        "database_statistics": database_stats,

        "misclassified_examples": misclassified_examples
    }


def main():

    parser = argparse.ArgumentParser(
        description="VoiceGuard scalability benchmark"
    )

    parser.add_argument(
        "--calls",
        type=int,
        default=1000
    )

    args = parser.parse_args()

    if args.calls <= 0:
        parser.error("--calls must be greater than zero")

    print("=" * 55)
    print("VOICEGUARD PERFORMANCE BENCHMARK")
    print("=" * 55)
    print(f"Total calls: {args.calls:,}")
    print("Mode: Deterministic rules + SQLite")
    print("Gemini API requests: Disabled")
    print()

    previous_db_path = os.environ.get(
        "VOICEGUARD_DB_PATH"
    )

    # Use an isolated database
    with tempfile.TemporaryDirectory() as directory:

        os.environ["VOICEGUARD_DB_PATH"] = str(
            Path(directory) / "benchmark.db"
        )

        try:

            report = run_benchmark(args.calls)

        finally:

            if previous_db_path is None:

                os.environ.pop(
                    "VOICEGUARD_DB_PATH",
                    None
                )

            else:

                os.environ["VOICEGUARD_DB_PATH"] = previous_db_path

    # Save benchmark report
    output_directory = (
        Path(__file__).resolve().parents[1]
        / "docs"
        / "reports"
    )

    output_directory.mkdir(
        parents=True,
        exist_ok=True
    )

    output_file = (
        output_directory
        / f"benchmark_{args.calls}_calls.json"
    )

    output_file.write_text(
        json.dumps(report, indent=4),
        encoding="utf-8"
    )

    print()
    print(json.dumps(report, indent=4))

    print()
    print(f"Report saved to: {output_file}")


if __name__ == "__main__":

    main()
