from functools import wraps

from django.contrib.auth.views import redirect_to_login
from django.shortcuts import render


def verified_required(view):
    @wraps(view)
    def wrapper(request, *args, **kwargs):
        if not request.user.is_authenticated:
            return redirect_to_login(request.get_full_path())
        if not request.user.is_email_verified:
            return render(request, "accounts/verify_required.html", status=403)
        return view(request, *args, **kwargs)

    return wrapper
