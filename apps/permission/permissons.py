from rest_framework.permissions import BasePermission

from permission.models import Permission
from users.models import User


class OnlySuperUserCan(BasePermission):
    def has_permission(self, request, view):
        if request.user.is_superuser:
            return True

    def has_object_permission(self, request, view, obj):
        if request.user.is_superuser:
            return True
