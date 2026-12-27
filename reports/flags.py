import hashlib
import hmac

from django import forms
from django.conf import settings
from django.core.cache import cache

from .models import Flag

FLAGS_PER_HOUR = 5


class FlagForm(forms.Form):
    reason = forms.ChoiceField(label="Причина", choices=Flag.Reason.choices)
    comment = forms.CharField(
        label="Комментарий (необязательно)",
        required=False,
        max_length=500,
        widget=forms.Textarea(attrs={"rows": 3}),
    )
    website = forms.CharField(required=False, widget=forms.HiddenInput)


def ip_hash(ip):
    return hmac.new(settings.SECRET_KEY.encode(), (ip or "").encode(), hashlib.sha256).hexdigest()


def flag_allowed(hashed_ip):
    key = f"flag-rate:{hashed_ip}"
    cache.add(key, 0, timeout=3600)
    if cache.get(key, 0) >= FLAGS_PER_HOUR:
        return False
    cache.incr(key)
    return True
