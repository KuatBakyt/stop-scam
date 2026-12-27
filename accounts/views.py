from django.contrib import messages
from django.core import signing
from django.core.mail import send_mail
from django.shortcuts import redirect, render
from django.template.loader import render_to_string
from django.urls import reverse

from audit.models import record_event

from .forms import RegistrationForm
from .models import User

VERIFY_SALT = "accounts.verify-email"
VERIFY_MAX_AGE = 60 * 60 * 24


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
