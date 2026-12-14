import os
import re


def normalize_whatsapp_number(raw, *, default_country=None):
    """Return digits-only international number, or empty string if unusable."""
    if not raw:
        return ""
    digits = re.sub(r"\D", "", str(raw))
    if not digits:
        return ""

    country = (default_country or os.environ.get("WHATSAPP_DEFAULT_COUNTRY") or "92").strip()
    country = re.sub(r"\D", "", country) or "92"

    if digits.startswith("00"):
        digits = digits[2:]

    if digits.startswith("0") and len(digits) in (10, 11):
        digits = country + digits.lstrip("0")
    elif len(digits) == 10 and not digits.startswith(country):
        # Local mobile without leading zero (common in some locales).
        digits = country + digits

    if len(digits) < 10 or len(digits) > 15:
        return ""
    return digits
