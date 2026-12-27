import hashlib
import hmac

from django.conf import settings
from django.core.cache import cache

FLAGS_PER_HOUR = 5


def ip_hash(ip):
    return hmac.new(settings.SECRET_KEY.encode(), (ip or "").encode(), hashlib.sha256).hexdigest()


def flag_allowed(hashed_ip):
    key = f"flag-rate:{hashed_ip}"
    cache.add(key, 0, timeout=3600)
    if cache.get(key, 0) >= FLAGS_PER_HOUR:
        return False
    cache.incr(key)
    return True
