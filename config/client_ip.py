from django.conf import settings


def client_ip(request):
    remote = request.META.get("REMOTE_ADDR", "")
    trusted = set(settings.TRUSTED_PROXY_IPS)
    if remote not in trusted:
        return remote

    chain = [item.strip() for item in request.META.get("HTTP_X_FORWARDED_FOR", "").split(",") if item.strip()]
    chain.append(remote)
    for ip in reversed(chain):
        if ip not in trusted:
            return ip
    return remote
