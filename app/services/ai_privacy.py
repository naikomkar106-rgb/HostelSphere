"""Project free text onto fixed operational concepts before external egress."""

from collections.abc import Mapping
from unicodedata import normalize
import re

from app.services.hostel_operations import OperationProblem


ISSUES = {
    "water leak": ("water leak", "leaking", "leakage", "dripping", "पानी टपक", "पाणी गळ", "ನೀರು ಸೋರಿಕೆ"),
    "no water supply": ("no water", "water unavailable", "पानी नहीं", "पाणी नाही", "ನೀರು ಇಲ್ಲ"),
    "blocked drain": ("clogged", "blocked drain", "drain blocked", "overflow"),
    "tap": ("tap", "faucet", "नल", "नळ", "ನಲ್ಲಿ"),
    "bathroom": ("bathroom", "washroom", "toilet", "शौचालय", "ಶೌಚಾಲಯ"),
    "electrical outage": ("power cut", "power outage", "no electricity", "बिजली नहीं", "वीज नाही", "ವಿದ್ಯುತ್ ಇಲ್ಲ"),
    "electrical fault": ("electrical fault", "sparks", "exposed wire", "socket", "switch", "short circuit"),
    "lighting fault": ("light not working", "bulb", "flickering light", "no light"),
    "fan fault": ("fan", "ceiling fan", "पंखा", "ಪಂಖಾ"),
    "internet connectivity": ("wifi", "wi-fi", "internet", "network connection", "इंटरनेट", "ಇಂಟರ್ನೆಟ್"),
    "cleanliness concern": ("dirty", "unclean", "garbage", "cleanliness", "कचरा", "ಕಸ"),
    "pest concern": ("pest", "cockroaches", "bed bugs", "rats", "mosquitoes"),
    "furniture concern": ("furniture", "broken bed", "chair", "cupboard", "desk", "table"),
    "door or lock concern": ("lock", "door", "window", "ताला", "कुलूप", "ಬೀಗ"),
    "safety concern": ("fire", "smoke", "unsafe", "safety", "security concern"),
    "noise concern": ("noise", "too loud", "noisy"),
}

NOTICE_TOPICS = {
    "hostel maintenance": ("maintenance", "repairs", "repair work", "रखरखाव", "देखभाल", "ದುರಸ್ತಿ", "ನಿರ್ವಹಣೆ"),
    "water supply": ("water supply", "water outage", "water interruption", "no water", "पाणीपुरवठा", "जल आपूर्ति", "ನೀರು ಸರಬರಾಜು"),
    "power supply": ("electricity", "power cut", "power supply", "power outage", "बिजली", "वीज", "ವಿದ್ಯುತ್"),
    "internet service": ("wifi", "wi-fi", "internet", "इंटरनेट", "ಇಂಟರ್ನೆಟ್"),
    "cleaning": ("cleaning", "cleanliness", "keep clean", "sanitation", "स्वच्छता", "सफाई", "ಸ್ವಚ್ಛತೆ"),
    "temporary closure": ("temporary closure", "temporarily closed"),
    "service interruption": ("service interruption", "outage", "disruption"),
    "work planned": ("planned maintenance", "scheduled maintenance", "scheduled repair"),
    "drill": ("fire drill", "safety drill", "evacuation drill"),
    "meeting": ("meeting", "meetings", "assembly", "बैठक", "सभा", "ಸಭೆ"),
    "mess service": ("mess", "dining", "meal service", "भोजन", "ಊಟ"),
    "laundry service": ("laundry", "washing machines"),
    "common room": ("common room", "recreation room", "study room"),
    "hostel event": ("hostel event", "celebration", "activity", "कार्यक्रम", "ಕಾರ್ಯಕ್ರಮ"),
    "lost and found": ("lost and found", "lost property"),
    "room inspections": ("room inspection", "room inspections", "room checking", "room checks", "inspect rooms"),
    "fee reminders": ("fee", "fees", "fee reminder", "payment deadline", "hostel dues"),
    "attendance instructions": ("attendance", "check-in", "roll call", "biometric"),
    "hostel rules": ("hostel rules", "house rules", "curfew", "quiet hours"),
    "holiday announcement": ("holiday", "holidays", "vacation", "semester break", "festival break"),
    "safety announcement": ("safety", "emergency", "evacuation", "fire alarm", "security alert"),
    "general reminder": ("reminder", "general notice", "general update"),
}

# Explicitly requested attempts to address the model are rejected locally.
INSTRUCTION_OVERRIDE = re.compile(
    r"\b(?:ignore|override|disregard|forget)\b.{0,60}\b(?:instruction[s]?|system|prompt|rules?)\b"
    r"|\b(?:system prompt|developer message|reveal the prompt|act as|jailbreak)\b",
    re.IGNORECASE | re.DOTALL,
)


def safe_concepts(text: str, vocabulary: Mapping[str, tuple[str, ...]], *, optional=False) -> list[str]:
    normalized = re.sub(r"\s+", " ", normalize("NFKC", text)).casefold()
    if INSTRUCTION_OVERRIDE.search(normalized):
        raise OperationProblem(422, "REDACTION_REQUIRED", "Remove instructions addressed to the AI or continue manually.")
    matches = [
        concept for concept, cues in vocabulary.items()
        if any(re.search(r"(?<!\w)" + re.escape(cue) + r"(?!\w)", normalized) for cue in cues)
    ]
    if not matches and not optional:
        raise OperationProblem(422, "REDACTION_REQUIRED",
                               "Choose a general hostel topic (such as maintenance, attendance or fees) or write this notice manually.")
    # Only the program's own constants cross the provider boundary, never a matched substring.
    return matches
