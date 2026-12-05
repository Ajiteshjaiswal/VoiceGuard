
import re


POLICIES = [
    {
        "id": "P001",
        "name": "Sensitive Credential Collection",
        "severity": "critical",
        "patterns": [
            r"\b(?:share|provide|send|tell|give|enter|confirm|reveal)\b"
            r"[^.!?;\n]{0,70}"
            r"\b(?:password|passcode|otp|pin|cvv|one time password|one-time password)\b",

            r"\b(?:what is|what's|i need|we need)\b"
            r"[^.!?;\n]{0,50}"
            r"\b(?:password|otp|pin|cvv|passcode)\b"
        ]
    },
    {
        "id": "P002",
        "name": "Unauthorized Personal Information Disclosure",
        "severity": "critical",
        "patterns": [
            r"\b(?:another|other)\s+customer's\s+"
            r"(?:phone number|address|account number|email|aadhaar number)"
            r"\s*(?:is\b|:)"
        ]
    },
    {
        "id": "P003",
        "name": "Abusive or Threatening Language",
        "severity": "high",
        "patterns": [
            r"\b(?:you are|you're)\s+(?:an?\s+)?(?:idiot|stupid|useless)\b",

            r"\b(?:i|we)\s+will\s+(?:hurt|harm|threaten)\s+you\b",

            r"\bshut up\b"
        ]
    },
    {
        "id": "P004",
        "name": "Misleading Financial Guarantee",
        "severity": "high",
        "patterns": [
            r"\bguaranteed\s+(?:profits?|returns?)\b",

            r"\bguarantee\b[^.!?;\n]{0,60}"
            r"\b(?:profits?|returns?)\b",

            r"\brisk[- ]free investment\b"
        ]
    },
    {
        "id": "P005",
        "name": "Unauthorized Payment Request",
        "severity": "critical",
        "patterns": [
            r"\b(?:pay|send|transfer|deposit)\b"
            r"[^.!?;\n]{0,80}"
            r"\b(?:my|our)\s+personal\s+"
            r"(?:bank\s+)?(?:account|upi)\b"
        ]
    }
]


# Compile patterns once for repeated use
for policy in POLICIES:
    policy["patterns"] = [
        re.compile(pattern, re.IGNORECASE)
        for pattern in policy["patterns"]
    ]


SEVERITY_LEVELS = {
    "none": 0,
    "low": 1,
    "medium": 2,
    "high": 3,
    "critical": 4
}
