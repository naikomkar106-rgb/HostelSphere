"""Validate public notice instructions locally before provider egress."""

from unicodedata import normalize
import re

from app.services.hostel_operations import OperationProblem


# Explicitly requested attempts to address the model are rejected locally.
INSTRUCTION_OVERRIDE = re.compile(
    r"\b(?:ignore|override|disregard|forget)\b.{0,60}\b(?:instruction[s]?|system|prompt|rules?)\b"
    r"|\b(?:system prompt|developer message|reveal the prompt|act as|jailbreak)\b",
    re.IGNORECASE | re.DOTALL,
)


# Free-form announcements are accepted only after a local privacy check.
PRIVATE_NOTICE = re.compile(
    r"https?://|www\.|[\w.+-]+@[\w.-]+\.[a-z]{2,}|"
    r"\b(?:passwords?|passcodes?|secret keys?|api keys?|tokens?|credentials?|otp|usn|srn|"
    r"personal records?|confidential|bank accounts?|account numbers?|roll numbers?|"
    r"student names?|medical records?|latitude|longitude|medical diagnosis|private contact)\b|"
    r"\b\d{1,3}\.\d{2,}\s*[,/]\s*-?\d{1,3}\.\d{2,}\b|"
    r"\b(?:\d[().+ \-]*){9,}\d\b|"
    r"\b(?=[\w-]*[a-zA-Z])(?=(?:[^\s-]*\d){3})[a-zA-Z0-9]+(?:-[a-zA-Z0-9]+)*\b|"
    r"\b(?:named|mr\.?|ms\.?|mrs\.?)\s+[A-Z][\w-]+|"
    r"(?:पासवर्ड|गोपनीय|ಮೊಬೈಲ್ ಸಂಖ್ಯೆ|ಗುಪ್ತಪದ|ಖಾಸಗಿ)",
    re.IGNORECASE,
)
LANGUAGE_NAMES = {"english": "en", "hindi": "hi", "marathi": "mr", "kannada": "kn",
                  "अंग्रेजी": "en", "इंग्रजी": "en", "हिंदी": "hi", "हिन्दी": "hi",
                  "मराठी": "mr", "कन्नड़": "kn", "कन्नड": "kn", "ಕನ್ನಡ": "kn",
                  "ಹಿಂದಿ": "hi", "ಮರಾಠಿ": "mr", "ಇಂಗ್ಲಿಷ್": "en"}
LANGUAGE_NAMES_PATTERN = "|".join(LANGUAGE_NAMES)
LANGUAGE_REQUEST = re.compile(
    rf"(?:\b(?:in|language\s*:|translate to)\s+({LANGUAGE_NAMES_PATTERN})(?!\w)"
    rf"|({LANGUAGE_NAMES_PATTERN})(?:\s+(?:में|मे|भाषेत|notice\b)|(?:मध्ये|ಯಲ್ಲಿ|ದಲ್ಲಿ))"
    rf"|^\s*({LANGUAGE_NAMES_PATTERN})\s*:)", re.IGNORECASE,
)
MARATHI_CUES = re.compile(r"आहे|आहेत|यांनी|करावे|भरावे|विद्यार्थ्यांनी|परीक्षेसाठी|येणार|कळविण्यात")


def notice_instruction(text):
    source = re.sub(r"\s+", " ", normalize("NFKC", text)).strip()
    if (INSTRUCTION_OVERRIDE.search(source) or PRIVATE_NOTICE.search(source)
            or any(ch in source for ch in "<>") or not any(ch.isalpha() for ch in source)):
        raise OperationProblem(422, "REDACTION_REQUIRED",
                               "Use a public announcement without personal or confidential details, or draft it manually.")
    requested = {LANGUAGE_NAMES[next(value for value in match if value).casefold()] for match in LANGUAGE_REQUEST.findall(source)}
    if len(requested) > 1:
        raise OperationProblem(422, "INVALID_INPUT", "Request one notice language at a time.")
    if requested:
        language = requested.pop()
    elif any("\u0c80" <= ch <= "\u0cff" and ch.isalpha() for ch in source):
        language = "kn"
    elif any("\u0900" <= ch <= "\u097f" and ch.isalpha() for ch in source):
        language = "mr" if MARATHI_CUES.search(source) else "hi"
    else:
        language = "en"
    return source, language
