import hashlib

from django.conf import settings
from django.contrib.auth.tokens import default_token_generator
from django.core import signing
from django.core.cache import cache
from django.core.mail import send_mail
from django.utils.encoding import force_bytes
from django.utils.http import urlsafe_base64_encode

VERIFY_SALT = "accounts.verify-email"
VERIFY_MAX_AGE = 60 * 60 * 24
LOGIN_ATTEMPTS_LIMIT = 5
LOGIN_LOCK_SECONDS = 15 * 60


def verification_token(user):
    return signing.TimestampSigner(salt=VERIFY_SALT).sign(str(user.pk))


def user_from_verification_token(token):
    from .models import User

    try:
        user_pk = signing.TimestampSigner(salt=VERIFY_SALT).unsign(token, max_age=VERIFY_MAX_AGE)
    except signing.BadSignature:
        return None
    return User.objects.filter(pk=user_pk).first()


def send_verification_email(user):
    url = f"{settings.FRONTEND_URL}/verify/{verification_token(user)}"
    body = (
        "Здравствуйте!\n\n"
        "Чтобы подтвердить email и начать пользоваться Stop Scam, перейдите по ссылке:\n\n"
        f"{url}\n\n"
        "Ссылка действует 24 часа. Если вы не регистрировались, проигнорируйте письмо.\n"
    )
    send_mail("Подтверждение email · Stop Scam", body, None, [user.email])


def send_password_reset_email(user):
    uid = urlsafe_base64_encode(force_bytes(user.pk))
    token = default_token_generator.make_token(user)
    url = f"{settings.FRONTEND_URL}/password-reset/confirm?uid={uid}&token={token}"
    body = (
        "Здравствуйте!\n\n"
        "Чтобы задать новый пароль, перейдите по ссылке:\n\n"
        f"{url}\n\n"
        "Ссылка действует 24 часа и работает один раз. Если вы не запрашивали восстановление, проигнорируйте письмо.\n"
    )
    send_mail("Восстановление пароля · Stop Scam", body, None, [user.email])


def login_throttle_key(email, ip):
    digest = hashlib.sha256(f"{email.strip().lower()}|{ip}".encode()).hexdigest()
    return f"login-fail:{digest}"


def login_is_locked(key):
    return cache.get(key, 0) >= LOGIN_ATTEMPTS_LIMIT


def record_login_failure(key):
    cache.add(key, 0, timeout=LOGIN_LOCK_SECONDS)
    cache.incr(key)


def clear_login_failures(key):
    cache.delete(key)
