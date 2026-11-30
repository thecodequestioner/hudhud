"""Server-side validation for public Hudhud forms."""
from datetime import date, datetime, timezone
from urllib.parse import urlsplit
import re

# Application deadlines are one exact moment in UTC, stored as 'YYYY-MM-DDTHH:MM:SSZ'.
UTC_DEADLINE_FORMAT = "%Y-%m-%dT%H:%M:%SZ"
_UTC_DEADLINE_RE = re.compile(r"\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}Z")


def parse_utc_deadline(value):
    """Return the value as 'YYYY-MM-DDTHH:MM:SSZ', or None if it is not a valid UTC moment."""
    if not _UTC_DEADLINE_RE.fullmatch(value or ""):
        return None
    try:
        return datetime.strptime(value, UTC_DEADLINE_FORMAT).strftime(UTC_DEADLINE_FORMAT)
    except ValueError:
        return None


def utc_now_text():
    """Current UTC time in the same format as stored deadlines."""
    return datetime.now(timezone.utc).strftime(UTC_DEADLINE_FORMAT)


LEVELS = {
    "secondary school", "pre-university", "bachelor's degree",
    "master's degree", "phd", "language proficiency", "other",
}
PROGRAM_TYPES = {
    "secondary school program", "university preparation program",
    "university degree", "language proficiency test", "other",
}
PROVIDER_TYPES = {
    "Secondary School", "University", "Non-Profit Institution", "State", "Other",
}
DURATION_TYPES = {"hours", "days", "weeks", "months", "years"}
GENDERS = {"male", "female", "any"}
DELIVERY_MODES = {"on-campus", "online", "blended"}
LANGUAGES = {"English", "Dari", "Pashto"}

FIELD_LIMITS = {
    "pm_name": 200, "pm_description": 5000, "theme": 200,
    "pm_note": 3000, "instruction_medium": 100,
    "pr_name": 200, "pr_description": 3000, "city": 120,
    "country": 120, "pr_note": 2000,
    "fb_user": 120, "fb_email": 254, "fb_message": 5000,
    "pm_url": 2048, "pr_url": 2048,
}
EMAIL_RE = re.compile(r"^[^\s@]+@[^\s@]+\.[^\s@]+$")


def clean_text(value):
    if value is None:
        return ""
    return value.replace("\r\n", "\n").replace("\r", "\n").strip()


def safe_web_url(value):
    value = clean_text(value)
    if not value:
        return ""
    try:
        parsed = urlsplit(value)
        if parsed.scheme.lower() not in {"http", "https"} or not parsed.hostname:
            return None
        if parsed.username or parsed.password:
            return None
        return value
    except ValueError:
        return None


def _check_lengths(form, fields):
    for name in fields:
        value = clean_text(form.get(name))
        if len(value) > FIELD_LIMITS[name]:
            return None, f"{name.replace('_', ' ').capitalize()} is too long."
        fields[name] = value
    return fields, None


def validate_program_form(form):
    fields = {name: clean_text(form.get(name)) for name in FIELD_LIMITS if name in {
        "pm_name", "pm_description", "theme", "pm_note", "instruction_medium",
        "pr_name", "pr_description", "city", "country", "pr_note", "pm_url", "pr_url",
    }}
    fields, error = _check_lengths(form, fields)
    if error:
        return None, error

    required = {
        "pm_name": "Program name", "pm_description": "Program description",
        "pr_name": "Provider name", "app_end_date": "Application end date",
    }
    for key, label in required.items():
        if not clean_text(form.get(key)):
            return None, f"{label} is required."

    fields.update({
        "level": clean_text(form.get("level")),
        "pm_type": clean_text(form.get("pm_type")),
        "duration_type": clean_text(form.get("duration_type")),
        "eligible_gender": clean_text(form.get("eligible_gender")),
        "delivery": clean_text(form.get("delivery")),
        "app_start_date": clean_text(form.get("app_start_date")),
        "app_end_date": clean_text(form.get("app_end_date")),
        "start_date": clean_text(form.get("start_date")),
        "end_date": clean_text(form.get("end_date")),
        "pm_url": clean_text(form.get("pm_url")),
        "pr_url": clean_text(form.get("pr_url")),
        "duration": clean_text(form.get("duration")),
        "pr_type": clean_text(form.get("pr_type")),
    })

    choices = [
        ("level", LEVELS, True, "Select a valid program level."),
        ("pm_type", PROGRAM_TYPES, True, "Select a valid program type."),
        ("pr_type", PROVIDER_TYPES, True, "Select a valid provider type."),
        ("duration_type", DURATION_TYPES, False, "Select a valid duration unit."),
        ("eligible_gender", GENDERS, False, "Select a valid eligibility option."),
        ("delivery", DELIVERY_MODES, False, "Select a valid delivery method."),
    ]
    for key, allowed, required_choice, message in choices:
        if fields[key] not in allowed:
            if fields[key] or required_choice:
                return None, message


    deadline = parse_utc_deadline(fields["app_end_date"])
    if deadline is None:
        return None, "Enter the application deadline as a date and time in UTC."
    fields["app_end_date"] = deadline

    for key in ("app_start_date", "start_date", "end_date"):
        if fields[key]:
            try:
                date.fromisoformat(fields[key])
            except ValueError:
                return None, "Enter dates in the date fields using the calendar controls."

    # [:10] compares only the date part, so a start date on the deadline's day is allowed.
    for start, end, label in (("app_start_date", "app_end_date", "application"), ("start_date", "end_date", "program")):
        if fields[start] and fields[end] and fields[start] > fields[end][:10]:
            return None, f"The {label} start date must be on or before its end date."



    if fields["duration"]:
        try:
            duration = int(fields["duration"])
            if duration < 0 or duration > 10000:
                raise ValueError
            fields["duration"] = duration
        except ValueError:
            return None, "Duration must be a whole number from 0 to 10000."
    else:
        fields["duration"] = None

    for key in ("pm_url", "pr_url"):
        checked = safe_web_url(fields[key])
        if checked is None:
            return None, "Website links must start with http:// or https://."
        fields[key] = checked or None

    return fields, None


def validate_feedback_form(form):
    fields = {
        "fb_user": clean_text(form.get("fb_user")),
        "fb_email": clean_text(form.get("fb_email")),
        "fb_message": clean_text(form.get("fb_message")),
    }
    fields, error = _check_lengths(form, fields)
    if error:
        return None, error
    if not fields["fb_message"]:
        return None, "Please enter a message."
    if fields["fb_email"] and not EMAIL_RE.match(fields["fb_email"]):
        return None, "Enter a valid email address or leave the field blank."
    return fields, None
