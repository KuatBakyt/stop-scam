from rest_framework.permissions import BasePermission

from reports.workflow import can_moderate


class IsVerifiedUser(BasePermission):
    def has_permission(self, request, view):
        return bool(request.user and request.user.is_authenticated and request.user.is_email_verified)


class IsModerator(BasePermission):
    def has_permission(self, request, view):
        return can_moderate(request.user)
