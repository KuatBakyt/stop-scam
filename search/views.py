from rest_framework.exceptions import ValidationError
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.throttling import ScopedRateThrottle
from rest_framework.views import APIView

from .models import IdentifierType
from .normalization import detect_type, normalize_domain
from .services import search_domain

UNSUPPORTED_MESSAGE = "Проверка этого типа пока недоступна. Вы можете отправить сообщение о нём."


class SearchView(APIView):
    permission_classes = [AllowAny]
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = "search"

    def get(self, request):
        query = request.query_params.get("q", "").strip()
        if not 3 <= len(query) <= 255:
            raise ValidationError({"q": ["Введите от 3 до 255 символов."]})

        identifier_type = detect_type(query)
        if identifier_type is None:
            raise ValidationError({"q": ["Не удалось распознать значение. Введите адрес сайта."]})

        if identifier_type != IdentifierType.DOMAIN:
            return Response(
                {
                    "query": {"type": identifier_type, "normalized": None},
                    "result": {"status": "unsupported", "message": UNSUPPORTED_MESSAGE},
                }
            )

        domain = normalize_domain(query)
        return Response(
            {
                "query": {"type": IdentifierType.DOMAIN, "normalized": domain},
                "result": search_domain(domain),
            }
        )
