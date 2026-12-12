"""Institutional scope labels and time conventions."""

from datetime import timedelta, timezone
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

try:
    INDIA = ZoneInfo('Asia/Kolkata')
except ZoneInfoNotFoundError:
    INDIA = timezone(timedelta(hours=5, minutes=30), 'IST')
HOSTELS = {
    "SHARADA-GIRLS": "Sharada Girls Hostel",
    "ANUJ-BOYS": "Anuj Boys Hostel",
}
DEPARTMENTS = {
    "CSE": "CSE", "CS-AI": "CS-AI", "CHEMICAL": "Chemical", "MECHANICAL": "Mechanical",
    "CIVIL": "Civil", "EC": "E&C", "EE": "E&E", "BIOMEDICAL": "BioMedical",
}


def scope_label(code):
    return HOSTELS.get(code, DEPARTMENTS.get(code, code))


def institutional_year(now):
    local = now.astimezone(INDIA)
    return local.year if local.month >= 6 else local.year - 1
