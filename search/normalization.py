import re
from urllib.parse import urlsplit

from .models import IdentifierType

DOMAIN_LABEL = r"[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?"
DOMAIN_RE = re.compile(rf"(?:{DOMAIN_LABEL}\.)+(?:xn--[a-z0-9-]{{2,59}}|[a-z]{{2,63}})")
EMAIL_RE = re.compile(r"[^@\s]+@[^@\s]+\.[^@\s]+")
PHONE_RE = re.compile(r"\+?\d[\d\s()\-]{6,18}\d")
USERNAME_RE = re.compile(r"@?[A-Za-z0-9_]{3,64}")


class InvalidDomain(ValueError):
    pass


def normalize_domain(raw):
    value = raw.strip().lower()
    if not value:
        raise InvalidDomain("empty")
    if "://" not in value:
        value = f"http://{value}"
    try:
        host = urlsplit(value).hostname
    except ValueError as exc:
        raise InvalidDomain("unparsable") from exc
    if not host:
        raise InvalidDomain("no host")
    host = host.rstrip(".")
    if host.startswith("www."):
        host = host[4:]
    if len(host) > 253 or not DOMAIN_RE.fullmatch(host):
        raise InvalidDomain("invalid domain")
    return host


def detect_type(raw):
    value = raw.strip()
    if EMAIL_RE.fullmatch(value):
        return IdentifierType.EMAIL
    if PHONE_RE.fullmatch(value):
        return IdentifierType.PHONE
    try:
        normalize_domain(value)
    except InvalidDomain:
        pass
    else:
        return IdentifierType.DOMAIN
    if USERNAME_RE.fullmatch(value):
        return IdentifierType.USERNAME
    return None
