import math 
import re
from datetime import datetime


# --- Custom errors -----------------------------------------------------------
# We inherit from ValueError so any code (or test) catching ValueError still
# works, but we add an "error_type" label that the errors table needs.
class CleaningError(ValueError):
    error_type = "invalid_format"


class MissingRequired(CleaningError):
    error_type = "missing_required";


# --- Settings ----------------------------------------------------------------
# Tried in this order; first match wins. Day-first is a business assumption:
# 03/04/2026 is read as 3 April. In production this would be configurable.
DATE_FORMATS = [
     "%Y-%m-%d",   # 2026-03-15
    "%d/%m/%Y",   # 15/03/2026
    "%d-%m-%Y",   # 15-03-2026
    "%b %d, %Y",  # Mar 15, 2026
    "%d.%m.%y",   # 15.03.26
    "%d.%m.%Y",   # 15.03.2026
]

PLATFORM_ALIASES = {"amzn": "Amazon", "amazon.in": "Amazon", "blink it": "Blinkit"}

def _text(value):
    if value is None:
        return ""
    return str(value).strip()

def clean_order_id(value):
    text = _text(value)
    if not text:
        raise CleaningError(f"unrecognized date: {text!r}")
    return text
    
def clean_sku(value):
    text = _text(value)
    if not text:
        raise MissingRequired("sku is required")
    return text.upper()  # "sku-12" and "SKU-12" are the same product

def clean_date(value):
    text = _text(value)
    if not text:
        return None
    for date in DATE_FORMATS:
        try:
            return datetime.strptime(text,date).date().isoformat()
        except ValueError:
            continue
    raise CleaningError(f"unrecognized date: {text!r}")

def clean_platform(value):
    text = _text(value)
    if not text:
        return None
    return PLATFORM_ALIASES.get(text.lower() , text.title())
# .get(key, default): use the alias if known, else just Title Case it

def clean_quantity(value):
    text = _text(value)
    try:
        number = float(text)
    except ValueError:
        raise CleaningError(f"quantity is not a number {text!r}")
    if not number.is_integer():
        raise CleaningError(f"quantity must be a whole number: {text!r}")
    if number < 0:
        raise CleaningError(f"quantity cannot be negative: {text!r}")
    return int(number)

def clean_price(value):
    text = _text(value)
    if not text:
        return None
    # Remove ₹, $, "Rs", "INR", commas, spaces. (?i) = ignore case.
    stripped = re.sub(r"(?i)[₹$,\s]|rs\.?|inr", "", text)
    try:
        number = float(stripped)
    except ValueError:
        raise CleaningError(f"price is not a number: {text!r}")
    if not math.isfinite(number):
        raise CleaningError(f"price is not a valid number: {text!r}")
    if number < 0:
        raise CleaningError(f"price cannot be negative: {text!r}")
    return number

def clean_city(value):
    text = _text(value)
    if not text:
        return None 
    return " ".join(text.split()).title()   # collapse "navi   mumbai" -> "Navi Mumbai"

# The pipeline loops over this, so adding a field later = one new line here.
FIELD_CLEANERS = {
    "order_id": clean_order_id,
    "sku": clean_sku,
    "order_date": clean_date,
    "platform": clean_platform,
    "quantity": clean_quantity,
    "price": clean_price,
    "city": clean_city,
}