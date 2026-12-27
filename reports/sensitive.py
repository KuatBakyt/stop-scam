import re

DIGIT_RUN_RE = re.compile(r"\d(?:[ -]?\d){10,18}")

SENSITIVE_LABELS = {
    "iin": "ИИН",
    "card": "номер банковской карты",
}


def _luhn_valid(number):
    total = 0
    for index, char in enumerate(reversed(number)):
        digit = int(char)
        if index % 2 == 1:
            digit *= 2
            if digit > 9:
                digit -= 9
        total += digit
    return total % 10 == 0


def find_sensitive_data(text):
    found = set()
    for match in DIGIT_RUN_RE.finditer(text):
        digits = re.sub(r"[ -]", "", match.group())
        if len(digits) == 12:
            found.add("iin")
        if 13 <= len(digits) <= 19 and _luhn_valid(digits):
            found.add("card")
    return sorted(found)
