from rest_framework import serializers

from .models import Menu, Permission
from users.models import User


class MenuSerializer(serializers.ModelSerializer):
    class Meta:
        model = Menu
        fields = "__all__"


class UserSerializer(serializers.ModelSerializer):
    class Meta:
        model = User
        fields = ("username",)


class PermissionSerializer(serializers.ModelSerializer):
    tester = serializers.CharField(source="tester.username", read_only=True)
    menu = serializers.CharField(source="menu.routers", read_only=True)
    project = serializers.CharField(source="project.name", read_only=True)

    class Meta:
        model = Permission
        fields = (
            "id",
            "tester",
            "menu",
            "project",
            "get_permission",
            "retrieve_permission",
            "post_permission",
            "put_or_patch_permission",
            "delete_permission",
        )

    def validate_get_permission(self, value):
        if self.initial_data["project"] == "allproject":
            if not value:
                raise serializers.ValidationError(
                    "当project为allproject路由时，get权限默认给True,再根据数据权限展示数据"
                )
            else:
                return value
