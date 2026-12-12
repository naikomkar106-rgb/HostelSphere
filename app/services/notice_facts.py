"""Canonical numeric facts in public notice instructions and drafts."""

from datetime import date
from decimal import Decimal
import re
from unicodedata import decimal, normalize

MONTHS = (
    ("jan", "january", "जनवरी", "जानेवारी", "ಜನವರಿ"),
    ("feb", "february", "फ़रवरी", "फरवरी", "फेब्रुवारी", "ಫೆಬ್ರವರಿ"),
    ("mar", "march", "मार्च", "ಮಾರ್ಚ್"),
    ("apr", "april", "अप्रैल", "एप्रिल", "ಏಪ್ರಿಲ್"),
    ("may", "मई", "मे", "ಮೇ"),
    ("jun", "june", "जून", "ಜೂನ್"),
    ("jul", "july", "जुलाई", "जुलै", "ಜುಲೈ"),
    ("aug", "august", "अगस्त", "ऑगस्ट", "ಆಗಸ್ಟ್"),
    ("sep", "sept", "september", "सितंबर", "सितम्बर", "सप्टेंबर", "ಸೆಪ್ಟೆಂಬರ್"),
    ("oct", "october", "अक्टूबर", "ऑक्टोबर", "ಅಕ್ಟೋಬರ್"),
    ("nov", "november", "नवंबर", "नवम्बर", "नोव्हेंबर", "ನವೆಂಬರ್"),
    ("dec", "december", "दिसंबर", "दिसम्बर", "डिसेंबर", "ಡಿಸೆಂಬರ್"),
)
MONTH_NUMBER = {name: i for i, aliases in enumerate(MONTHS, 1) for name in aliases}
MONTH = "|".join(sorted(MONTH_NUMBER, key=len, reverse=True))
DAY = r"[0-9]{1,2}(?:st|nd|rd|th)?"
DATE = re.compile(
    rf"(?<!\w)(?:(?P<iso_year>[0-9]{{4}})-(?P<iso_month>[0-9]{{2}})-(?P<iso_day>[0-9]{{2}})"
    rf"|(?P<num_day>[0-9]{{1,2}})/(?P<num_month>[0-9]{{1,2}})(?:/(?P<num_year>[0-9]{{4}}))?"
    rf"|(?P<day>{DAY})\s+(?P<month>{MONTH})\.?(?:[ ,]+(?P<year>[0-9]{{4}}))?"
    rf"|(?P<month_first>{MONTH})\.?\s+(?P<day_last>{DAY})(?:[ ,]+(?P<year_last>[0-9]{{4}}))?)(?![\w/-])"
)
AM = r"a\.?\s*m\.?"
PM = r"p\.?\s*m\.?"
LOCAL_MERIDIEMS = {
    "सुबह": "am", "सकाळी": "am", "ಬೆಳಿಗ್ಗೆ": "am",
    "दोपहर": "pm", "शाम": "pm", "दुपारी": "pm", "सायंकाळी": "pm",
    "संध्याकाळी": "pm", "ಮಧ್ಯಾಹ್ನ": "pm", "ಸಂಜೆ": "pm",
}
LOCAL = "|".join(LOCAL_MERIDIEMS)
TIME = re.compile(
    rf"(?<!\w)(?:(?P<local>{LOCAL})\s+(?P<local_hour>[0-9]{{1,2}})(?:[:.](?P<local_minute>[0-9]{{2}}))?"
    rf"|(?P<hour>[0-9]{{1,2}})(?:[:.](?P<minute>[0-9]{{2}}))?\s*(?P<part>{AM}|{PM})"
    rf"|(?P<military>[0-9]{{1,2}}):(?P<military_minute>[0-9]{{2}})|(?P<named>noon|midnight))(?!\w)"
)
TIME_RANGE = re.compile(r"\s*(?:to|until|till|through|[-–—]|से|पासून|ರಿಂದ|ಇಂದ)\s*")
NUMBER_TEXT = r"[+-]?(?:[0-9]{1,3}(?:,[0-9]{3})+|[0-9]{1,2}(?:,[0-9]{2})+,[0-9]{3}|[0-9]+)(?:\.[0-9]+)?"
CURRENCY = r"(?:₹|rs\.?|inr|rupees?|रुपये|रुपए|रुपयांची|ರೂಪಾಯಿ|ರೂ\.)"
AMOUNT = re.compile(
    rf"(?<!\w)(?:{CURRENCY}\s*(?P<prefix_value>{NUMBER_TEXT})|(?P<suffix_value>{NUMBER_TEXT})\s*{CURRENCY})(?![\w]|,[0-9])"
)
QUANTITY = re.compile(rf"{NUMBER_TEXT}(?![0-9]|,[0-9])")
RELATIVE = {
    "day after tomorrow": 2, "परसों": 2, "परवा": 2, "ನಾಡಿದ್ದು": 2,
    "tomorrow": 1, "tommorow": 1, "tomorow": 1, "उद्या": 1, "कल": 1, "ನಾಳೆ": 1,
    "today": 0, "आज": 0, "ಇಂದು": 0,
}
RELATIVE_DAY = re.compile(r"(?<!\w)(?:" + "|".join(sorted(RELATIVE, key=len, reverse=True)) + r")(?!\w)")


def date_value(match):
    parts = match.groupdict()
    year = parts["iso_year"] or parts["num_year"] or parts["year"] or parts["year_last"]
    month = parts["iso_month"] or parts["num_month"]
    month = int(month) if month else MONTH_NUMBER[parts["month"] or parts["month_first"]]
    day = parts["iso_day"] or parts["num_day"] or parts["day"] or parts["day_last"]
    # Use a leap-year sentinel only for validating a date without a supplied year.
    day = int(re.match(r"[0-9]+", day).group())
    year = int(year) if year else None
    date(year if year is not None else 2000, month, day)
    return month, day, year


def time_value(match):
    if match["named"]:
        return 720 if match["named"] == "noon" else 0
    hour = int(match["local_hour"] or match["hour"] or match["military"])
    minute = int(match["local_minute"] or match["minute"] or match["military_minute"] or 0)
    if match["military"]:
        if hour > 23 or minute > 59:
            raise ValueError("Invalid clock time")
        return hour * 60 + minute
    if not 1 <= hour <= 12 or minute > 59:
        raise ValueError("Invalid clock time")
    meridiem = LOCAL_MERIDIEMS[match["local"]] if match["local"] else match["part"][0]
    return (hour % 12 + (12 if meridiem.startswith("p") else 0)) * 60 + minute


def notice_facts(text):
    """Extract typed facts. Repeat mentions do not create a new fact."""
    remaining = "".join(str(decimal(char)) if char.isdecimal() else char
                        for char in normalize("NFKC", text).casefold())
    rules = (
        ("date", DATE, date_value),
        ("time", TIME, time_value),
        ("amount", AMOUNT, lambda match: Decimal((match["prefix_value"] or match["suffix_value"]).replace(",", ""))),
        ("relative_day", RELATIVE_DAY, lambda match: RELATIVE[match.group()]),
        ("quantity", QUANTITY, lambda match: Decimal(match.group().replace(",", ""))),
    )
    facts = {}
    for kind, pattern, convert in rules:
        values = {}
        matches = list(pattern.finditer(remaining))
        for match in matches:
            values[convert(match)] = None
        facts[kind] = tuple(values)
        if kind == "time":
            ranges = ((time_value(first), time_value(second))
                      for first, second in zip(matches, matches[1:])
                      if TIME_RANGE.fullmatch(remaining[first.end():second.start()])
                      or (remaining[first.end():second.start()].strip() == "and"
                          and re.search(r"\bbetween\s*$", remaining[max(0, first.start() - 20):first.start()])))
            facts["time_range"] = tuple(dict.fromkeys(ranges))
        # Erase matched spans after each pass so date and time digits are not counted as bare numbers.
        remaining = pattern.sub(lambda match: " " * len(match.group()), remaining)
    return facts


def preserves_notice_facts(source, title, body):
    try:
        supplied, heading, rendered = map(notice_facts, (source, title, body))
    except (ValueError, ArithmeticError):
        return False
    for kind, values in supplied.items():
        expected = set(values)
        actual = set(rendered[kind])
        if not set(heading[kind]).issubset(expected):
            return False
        # An explicit calendar date can stand on its own when "tomorrow" was also supplied.
        if kind == "relative_day" and supplied["date"]:
            if actual.issubset(expected):
                continue
        if actual != expected:
            return False
        if kind in ("time", "date") and rendered[kind] != values:
            return False
    return True
