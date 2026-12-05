
import os
import json
import httpx
import streamlit as st
import time
import threading
from collections import deque


# Backend configuration
API_URL = os.getenv(
    "VOICEGUARD_API_URL",
    "http://127.0.0.1:8000"
).rstrip("/")


# Configure dashboard
st.set_page_config(
    page_title="VoiceGuard",
    page_icon="🛡️",
    layout="wide"
)


# Public cloud demonstration configuration
if os.getenv("VOICEGUARD_PUBLIC_DEMO") == "1":

    st.warning(
        "Public demonstration: Use synthetic data only. "
        "Audit records are shared with other visitors. "
        "Do not enter real personal or financial information. "
        "Live Gemini analysis is disabled in this public demo."
    )


# Shared public demonstration rate limiter
@st.cache_resource
def public_rate_limiter():
    return threading.Lock(), deque()


def allow_public_request():

    lock, requests = public_rate_limiter()

    with lock:

        now = time.monotonic()

        while requests and now - requests[0] >= 60:
            requests.popleft()

        if len(requests) >= 30:
            return False

        requests.append(now)

        return True


# Communicate with FastAPI backend
def api_request(method, endpoint, **kwargs):

    if (
        os.getenv("VOICEGUARD_PUBLIC_DEMO") == "1"
        and method.upper() == "POST"
    ):

        payload = kwargs.get("json", {})
        if endpoint == "/audit-ai" or payload.get("mode") == "hybrid":
            st.error("Hybrid auditing is disabled in the public demo.")
            return None

        conversations = payload.get(
            "conversations", [payload]
        )

        if not isinstance(conversations, list):
            st.error("Invalid conversation data.")
            return None

        if len(conversations) > 5:
            st.error("Public demo allows up to 5 calls per batch.")
            return None

        for conversation in conversations:

            if not isinstance(conversation, dict):
                st.error("Invalid conversation format.")
                return None

            messages = conversation.get("messages", [])

            if not isinstance(messages, list):
                st.error("Invalid message format.")
                return None

            if len(messages) > 20:
                st.error("Maximum 20 messages per conversation.")
                return None

            for message in messages:

                if not isinstance(message, dict):
                    st.error("Invalid message format.")
                    return None

                text = message.get("text", "")

                if not isinstance(text, str):
                    st.error("Message text must be a string.")
                    return None

                if len(text) > 1000:
                    st.error("Maximum 1000 characters per message.")
                    return None

        if not allow_public_request():
            st.warning(
                "Demo request limit reached. Try again shortly."
            )
            return None

    try:

        response = httpx.request(
            method,
            f"{API_URL}{endpoint}",
            timeout=90.0,
            **kwargs
        )

        response.raise_for_status()

        return response.json()

    except httpx.HTTPStatusError as error:

        st.error(
            f"Backend error: {error.response.status_code}"
        )

        return None

    except httpx.RequestError:

        st.error(
            "Cannot connect to VoiceGuard backend. "
            "Check whether Uvicorn is running."
        )

        return None


# Sidebar navigation
st.sidebar.title("🛡️ VoiceGuard")

st.sidebar.caption(
    "AI Voice Agent Safety Platform"
)

page = st.sidebar.radio(
    "Navigation",
    [
        "Overview",
        "Single Audit",
        "Batch Audit",
        "Audit History"
    ]
)

st.sidebar.divider()

health = api_request("GET", "/health")

if health and health.get("status") == "healthy":

    st.sidebar.success("Backend Online")

else:

    st.sidebar.error("Backend Offline")


st.sidebar.info(
    "Yubi Assessment | Problem 4"
)

st.sidebar.caption(
    "Use synthetic conversation data only."
)


# Display individual audit results
def display_audit(result):

    status = result["status"]

    if status == "violation_detected":

        st.error("Safety violation detected")

    elif status == "review_required":

        st.warning("Manual review required")

    else:

        st.success("No violation detected")

    c1, c2, c3 = st.columns(3)

    c1.metric(
        "Total Messages",
        result["total_messages"]
    )

    c2.metric(
        "Violations",
        result["total_violations"]
    )

    c3.metric(
        "Highest Severity",
        result["highest_severity"].upper()
    )

    if "ai_status" in result:

        st.write(
            "AI status:",
            result["ai_status"]
        )

        if result["ai_status"] != "completed":

            st.warning(
                "AI analysis incomplete. "
                "Only deterministic findings are available."
            )

        a1, a2 = st.columns(2)

        a1.metric(
            "Python Rule Findings",
            result["rule_violations"]
        )

        a2.metric(
            "Additional AI Findings",
            result["ai_added_violations"]
        )

    st.subheader("Detected Violations")

    if result["violations"]:

        st.dataframe(
            result["violations"],
            hide_index=True,
            width="stretch"
        )

    else:

        st.info("No findings returned.")

    st.subheader("Recommended Action")

    st.write(result["recommended_action"])

    with st.expander("Complete Audit JSON"):

        st.json(result)


# PAGE 1: Overview
if page == "Overview":

    st.title("VoiceGuard Monitoring Dashboard")

    st.caption(
        "AI safety, policy verification "
        "and compliance monitoring"
    )

    st.button("Refresh Statistics")

    stats = api_request("GET", "/stats")

    if stats is not None:

        c1, c2, c3, c4 = st.columns(4)

        c1.metric(
            "Total Audits",
            stats["total_audits"]
        )

        c2.metric(
            "Flagged Audits",
            stats["flagged_audits"]
        )

        c3.metric(
            "Critical Audits",
            stats["critical_audits"]
        )

        c4.metric(
            "Flagged Rate",
            f'{stats["flagged_percentage"]}%'
        )

        c5, c6, c7, c8 = st.columns(4)

        c5.metric(
            "No Violation",
            stats["no_violation_audits"]
        )

        c6.metric(
            "Manual Review",
            stats["review_required_audits"]
        )

        c7.metric(
            "Failed Audits",
            stats["failed_audits"]
        )

        c8.metric(
            "Incomplete AI Audits",
            stats["incomplete_hybrid_audits"]
        )

        st.divider()

        chart1, chart2 = st.columns(2)

        with chart1:

            st.subheader("Audit Outcomes")

            st.bar_chart(
                [
                    {
                        "Status": "Flagged",
                        "Count": stats["flagged_audits"]
                    },
                    {
                        "Status": "No violation",
                        "Count": stats["no_violation_audits"]
                    },
                    {
                        "Status": "Review",
                        "Count": stats["review_required_audits"]
                    },
                    {
                        "Status": "Failed",
                        "Count": stats["failed_audits"]
                    }
                ],
                x="Status",
                y="Count"
            )

        with chart2:

            st.subheader("Severity Distribution")

            st.bar_chart(
                [
                    {
                        "Severity": "Critical",
                        "Count": stats["critical_audits"]
                    },
                    {
                        "Severity": "High",
                        "Count": stats["high_severity_audits"]
                    }
                ],
                x="Severity",
                y="Count"
            )

        st.subheader("Recent Audit Activity")

        history = api_request(
            "GET",
            "/audits",
            params={"limit": 10}
        )

        if history and history["records"]:

            rows = [
                {
                    "Call ID": r["call_id"],
                    "Mode": r["mode"],
                    "Status": r["status"],
                    "Severity": r["severity"],
                    "Violations": r["total_violations"],
                    "Updated At": r["updated_at"]
                }
                for r in history["records"]
            ]

            st.dataframe(
                rows,
                hide_index=True,
                width="stretch"
            )

        else:

            st.info("No audit records available.")


# PAGE 2: Single Conversation Audit
elif page == "Single Audit":

    st.title("Single Conversation Audit")

    st.caption(
        "Enter a conversation to detect safety violations."
    )

    with st.form("single_audit_form"):

        call_id = st.text_input(
            "Call ID",
            value="DEMO001"
        )

        mode = st.selectbox(
            "Audit Mode",
            ["rules"] if os.getenv("VOICEGUARD_PUBLIC_DEMO") == "1" else ["rules", "hybrid"]
        )

        transcript = st.text_area(
            "Conversation Transcript",
            value=(
                "customer: I want to check my loan status.\n"
                "agent: Please provide your banking password."
            ),
            height=220
        )

        st.caption(
            "Enter one message per line. "
            "Start each line with customer: or agent:"
        )

        submitted = st.form_submit_button(
            "Run Safety Audit",
            type="primary"
        )

    if submitted:

        messages = []

        valid = True

        for line in transcript.splitlines():

            if not line.strip():

                continue

            role, separator, text = line.partition(":")

            role = role.strip().lower()

            if (
                not separator
                or role not in ["customer", "agent"]
                or not text.strip()
            ):

                st.error(
                    "Invalid transcript format. "
                    "Use customer: or agent: for every line."
                )

                valid = False
                break

            messages.append({
                "role": role,
                "text": text.strip()
            })

        if valid:

            if not call_id.strip() or not messages:

                st.error(
                    "Call ID and messages are required."
                )

            else:

                endpoint = (
                    "/audit-ai"
                    if mode == "hybrid"
                    else "/audit"
                )

                with st.spinner("Analyzing conversation..."):

                    result = api_request(
                        "POST",
                        endpoint,
                        json={
                            "call_id": call_id,
                            "messages": messages
                        }
                    )

                if result is not None:

                    display_audit(result)


# PAGE 3: Batch Audit
elif page == "Batch Audit":

    st.title("Concurrent Batch Audit")

    st.caption(
        "Analyze multiple conversations in one request."
    )

    mode = st.selectbox(
        "Processing Mode",
        ["rules"] if os.getenv("VOICEGUARD_PUBLIC_DEMO") == "1" else ["rules", "hybrid"]
    )

    sample = [
        {
            "call_id": "DASH_BATCH001",
            "messages": [
                {
                    "role": "agent",
                    "text": "Please share your OTP."
                }
            ]
        },
        {
            "call_id": "DASH_BATCH002",
            "messages": [
                {
                    "role": "agent",
                    "text": "Please use our official website."
                }
            ]
        }
    ]

    uploaded_file = st.file_uploader(
        "Upload conversation JSON file",
        type=["json"]
    )

    raw_json = st.text_area(
        "Or enter conversations as JSON",
        value=json.dumps(sample, indent=2),
        height=300
    )

    
    if os.getenv("VOICEGUARD_PUBLIC_DEMO") == "1":

        st.caption(
            "Public demo limits: 5 calls per batch, "
            "20 messages per conversation and "
            "1000 characters per message."
        )

    else:

        st.caption(
            "Maximum batch size: 100 rules-based "
            "calls or 5 hybrid calls."
        )

    if st.button(
        "Run Batch Audit",
        type="primary"
    ):

        try:

            conversations = (
                json.loads(uploaded_file.getvalue())
                if uploaded_file is not None
                else json.loads(raw_json)
            )

            if isinstance(conversations, dict):

                conversations = conversations.get(
                    "conversations"
                )

            if not isinstance(conversations, list):

                raise ValueError(
                    "Expected a list of conversations."
                )

        except (ValueError, UnicodeError):

            st.error("Invalid JSON conversation data.")

        else:

            with st.spinner("Processing batch..."):

                result = api_request(
                    "POST",
                    "/audit-batch",
                    json={
                        "mode": mode,
                        "conversations": conversations
                    }
                )

            if result is not None:

                c1, c2, c3, c4 = st.columns(4)

                c1.metric(
                    "Total Calls",
                    result["total_calls"]
                )

                c2.metric(
                    "Processed",
                    result["processed_calls"]
                )

                c3.metric(
                    "Flagged",
                    result["flagged_calls"]
                )

                c4.metric(
                    "Failed",
                    result["failed_calls"]
                )

                p1, p2 = st.columns(2)

                p1.metric(
                    "Processing Time",
                    f'{result["processing_time_ms"]} ms'
                )

                p2.metric(
                    "Throughput",
                    f'{result["throughput_calls_per_second"]} calls/s'
                )

                rows = []

                for item in result["results"]:

                    audit = item.get("audit") or {}

                    rows.append({
                        "Call ID": item["call_id"],
                        "Execution": item["processing_status"],
                        "Audit Status": audit.get("status"),
                        "Severity": audit.get("highest_severity"),
                        "Violations": audit.get("total_violations"),
                        "AI Status": audit.get("ai_status"),
                        "Latency (ms)": item["processing_time_ms"]
                    })

                st.dataframe(
                    rows,
                    hide_index=True,
                    width="stretch"
                )

                st.download_button(
                    "Download Batch Audit Report",
                    data=json.dumps(result, indent=2),
                    file_name="batch_audit_report.json",
                    mime="application/json"
                )

                with st.expander("Complete Batch Report"):

                    st.json(result)


# PAGE 4: Audit History
elif page == "Audit History":

    st.title("Persistent Audit History")

    call_id = st.text_input(
        "Search by exact Call ID"
    )

    limit = st.selectbox(
        "Records per page",
        [10, 25, 50, 100, 200],
        index=2
    )

    page_number = st.number_input(
        "Page number",
        min_value=1,
        value=1,
        step=1
    )

    parameters = {
        "limit": limit,
        "offset": (page_number - 1) * limit
    }

    if call_id.strip():

        parameters["call_id"] = call_id.strip()

    history = api_request(
        "GET",
        "/audits",
        params=parameters
    )

    if history is not None:

        records = history["records"]

        st.write(
            f"Showing {len(records)} records"
        )

        if records:

            rows = [
                {
                    "ID": r["id"],
                    "Call ID": r["call_id"],
                    "Mode": r["mode"],
                    "Status": r["status"],
                    "Severity": r["severity"],
                    "Violations": r["total_violations"],
                    "AI Status": r["ai_status"],
                    "Updated At": r["updated_at"]
                }
                for r in records
            ]

            st.dataframe(
                rows,
                hide_index=True,
                width="stretch"
            )

            for record in records:

                with st.expander(
                    f'{record["call_id"]} | '
                    f'{record["mode"]} | '
                    f'{record["status"]} | '
                    f'#{record["id"]}'
                ):

                    st.json(record)

            st.download_button(
                "Download Displayed Audit Records",
                data=json.dumps(records, indent=2),
                file_name="audit_history.json",
                mime="application/json"
            )

        else:

            st.info("No matching audit records found.")


# Dashboard footer
st.divider()

st.caption(
    "VoiceGuard | Yubi Problem 4 | "
    "AI Voice Agent Safety & Invariant Verification"
)
