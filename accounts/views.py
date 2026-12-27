import hashlib

from django.contrib import messages
from django.contrib.auth.views import LoginView
from django.core import signing
from django.core.cache import cache
from django.core.mail import send_mail
from django.shortcuts import redirect, render
from django.template.loader import render_to_string
from django.urls import reverse

from audit.models import record_event

from .forms import LoginForm, RegistrationForm
from .models import User

VERIFY_SALT = "accounts.verify-email"
VERIFY_MAX_AGE = 60 * 60 * 24
LOGIN_ATTEMPTS_LIMIT = 5
LOGIN_LOCK_SECONDS = 15 * 60


class ThrottledLoginView(LoginView):
    template_name = "accounts/login.html"
    authentication_form = LoginForm
    redirect_authenticated_user = True

    def _throttle_key(self):
        username = self.request.POST.get("username", "").strip().lower()
        ip = self.request.META.get("REMOTE_ADDR", "")
        digest = hashlib.sha256(f"{username}|{ip}".encode()).hexdigest()
        return f"login-fail:{digest}"

    def post(self, request, *args, **kwargs):
        key = self._throttle_key()
        if cache.get(key, 0) >= LOGIN_ATTEMPTS_LIMIT:
            form = self.get_form()
            form.add_error(None, "Слишком много неудачных попыток. Попробуйте через 15 минут.")
            return self.render_to_response(self.get_context_data(form=form))

        response = super().post(request, *args, **kwargs)
        if request.user.is_authenticated:
            cache.delete(key)
        else:
            cache.add(key, 0, timeout=LOGIN_LOCK_SECONDS)
            cache.incr(key)
        return response


def _signer():
    return signing.TimestampSigner(salt=VERIFY_SALT)


def send_verification_email(request, user):
    token = _signer().sign(str(user.pk))
    url = request.build_absolute_uri(reverse("verify-email", args=[token]))
    body = render_to_string("accounts/email/verify_email.txt", {"url": url})
    send_mail("Подтверждение email · Stop Scam", body, None, [user.email])


def register(request):
    if request.user.is_authenticated:
        return redirect("home")

    if request.method == "POST":
        form = RegistrationForm(request.POST)
        if form.is_valid():
            email = form.cleaned_data["email"]
            # Одинаковый ответ для нового и существующего адреса: форма не раскрывает, есть ли аккаунт.
            if not User.objects.filter(email=email).exists():
                user = User.objects.create_user(email=email, password=form.cleaned_data["password1"])
                record_event("user.register", "user", user.pk)
                send_verification_email(request, user)
            return redirect("verify-sent")
    else:
        form = RegistrationForm()

    return render(request, "accounts/register.html", {"form": form})


def verify_sent(request):
    return render(request, "accounts/verify_sent.html")


def verify_email(request, token):
    try:
        user_pk = _signer().unsign(token, max_age=VERIFY_MAX_AGE)
    except signing.BadSignature:
        return render(request, "accounts/verify_invalid.html", status=400)

    user = User.objects.filter(pk=user_pk).first()
    if user is None:
        return render(request, "accounts/verify_invalid.html", status=400)

    if not user.is_email_verified:
        user.is_email_verified = True
        user.save(update_fields=["is_email_verified"])
        record_event("user.email_verified", "user", user.pk)

    messages.success(request, "Email подтверждён. Теперь можно войти.")
    return redirect("login")
