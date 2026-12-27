import logging
import uuid

from rest_framework import status
from rest_framework.exceptions import ValidationError
from rest_framework.response import Response
from rest_framework.views import exception_handler as drf_exception_handler

logger = logging.getLogger(__name__)

ERROR_CODES = {
    status.HTTP_400_BAD_REQUEST: "validation_error",
    status.HTTP_401_UNAUTHORIZED: "authentication_required",
    status.HTTP_403_FORBIDDEN: "forbidden",
    status.HTTP_404_NOT_FOUND: "not_found",
    status.HTTP_405_METHOD_NOT_ALLOWED: "method_not_allowed",
    status.HTTP_429_TOO_MANY_REQUESTS: "rate_limited",
}

DEFAULT_MESSAGES = {
    "validation_error": "Проверьте заполненные поля.",
    "authentication_required": "Войдите в аккаунт, чтобы продолжить.",
    "forbidden": "Недостаточно прав для этого действия.",
    "not_found": "Ресурс не найден.",
    "method_not_allowed": "Метод не поддерживается.",
    "rate_limited": "Слишком много запросов. Попробуйте позже.",
    "internal_error": "Внутренняя ошибка. Попробуйте позже.",
}


def exception_handler(exc, context):
    response = drf_exception_handler(exc, context)
    request_id = str(uuid.uuid4())

    if response is None:
        logger.exception("Unhandled API error", extra={"request_id": request_id})
        return Response(
            {"error": {"code": "internal_error", "message": DEFAULT_MESSAGES["internal_error"], "request_id": request_id}},
            status=status.HTTP_500_INTERNAL_SERVER_ERROR,
        )

    code = ERROR_CODES.get(response.status_code, "error")
    error = {
        "code": code,
        "message": DEFAULT_MESSAGES.get(code, "Ошибка запроса."),
        "request_id": request_id,
    }

    if isinstance(exc, ValidationError) and isinstance(exc.detail, dict):
        error["fields"] = {
            field: [str(message) for message in (messages if isinstance(messages, list) else [messages])]
            for field, messages in exc.detail.items()
        }
    elif isinstance(exc, ValidationError):
        error["message"] = " ".join(str(message) for message in exc.detail)

    response.data = {"error": error}
    return response
