from django.http import Http404
from django.shortcuts import render

from catalog.models import Category
from search.models import IdentifierType
from search.normalization import InvalidDomain, detect_type, normalize_domain
from search.services import search_domain
from search.views import UNSUPPORTED_MESSAGE


def home(request):
    return render(
        request,
        "web/home.html",
        {"categories": Category.objects.filter(is_active=True)},
    )


LEGAL_PAGES = {
    "rules": "Правила публикации",
    "privacy": "Политика конфиденциальности",
    "terms": "Пользовательское соглашение",
}


def legal(request, page):
    if page not in LEGAL_PAGES:
        raise Http404
    return render(request, f"legal/{page}.html", {"page_title": LEGAL_PAGES[page]})


def search_page(request):
    query = request.GET.get("q", "").strip()
    context = {"query": query, "error": None}

    if query:
        if not 3 <= len(query) <= 255:
            context["error"] = "Введите от 3 до 255 символов."
        else:
            identifier_type = detect_type(query)
            if identifier_type is None:
                context["error"] = "Не удалось распознать значение. Введите адрес сайта."
            elif identifier_type != IdentifierType.DOMAIN:
                context["unsupported_message"] = UNSUPPORTED_MESSAGE
            else:
                try:
                    domain = normalize_domain(query)
                except InvalidDomain:
                    context["error"] = "Не удалось распознать адрес сайта."
                else:
                    context["domain"] = domain
                    context["result"] = search_domain(domain)

    return render(request, "web/search.html", context)
