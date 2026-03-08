"""
============================
Project: HttpTest
Author:益世界- 弗拉格
Time:2023/6/19 14:02
E-mail:fulage@ewan.cn
Company:益世界
Site: https://www.yiworld.com/
============================
"""

from django.contrib.auth.models import update_last_login
from rest_framework import serializers
from rest_framework.validators import UniqueValidator
from rest_framework_simplejwt.serializers import (
    TokenObtainPairSerializer,
    TokenRefreshSerializer,
)
from rest_framework_simplejwt.settings import api_settings
from django.contrib.auth import get_user_model
from django.contrib.auth.hashers import check_password

from .models import User


class UserSerializer(serializers.ModelSerializer):
    class Meta:
        model = User
        fields = ("id", "username", "email", "mobile", "is_superuser")


class TokenSerializer:
    def validate(self, attrs):
        attrs = super().validate(attrs)
        attrs["token"] = attrs.pop("access")
        return attrs


class LoginSerializer(TokenSerializer, TokenObtainPairSerializer):
    def validate(self, attrs):
        data = super().validate(attrs)
        data["username"] = self.user.username
        data["id"] = self.user.id
        data["msg"] = "登录成功"
        data["is_superuser"] = self.user.is_superuser

        if api_settings.UPDATE_LAST_LOGIN:
            update_last_login(None, self.user)
        return data


class RefreshSerializer(TokenSerializer, TokenRefreshSerializer):
    pass


class UserRegisterSerializer(serializers.ModelSerializer):
    password_confirm = serializers.CharField(
        label="密码确认",
        help_text="密码确认",
        min_length=6,
        max_length=11,
        write_only=True,
        error_messages={
            "min_length": "仅允许6 - 11个字符的密码",
            "max_length": "仅允许6-11个字符的密码",
        },
    )

    class Meta:
        model = User
        fields = ("id", "username", "password", "password_confirm", "email", "mobile")
        extra_kwargs = {
            "username": {
                "label": "用户名",
                "help_text": "用户名",
                "min_length": 6,
                "max_length": 20,
                "error_messages": {
                    "min_length": "仅允许6 - 20个字符的用户名",
                    "max_length": "仅允许6-20个字符的用户名",
                },
            },
            "password": {
                "label": "密码",
                "help_text": "密码",
                "min_length": 6,
                "max_length": 11,
                "error_messages": {
                    "min_length": "仅允许6 - 11个字符的密码",
                    "max_length": "仅允许6-11个字符的密码",
                },
            },
            "email": {
                "label": "邮箱",
                "help_text": "邮箱",
                "required": True,
                "allow_blank": True,
                "validators": [
                    UniqueValidator(queryset=User.objects.all(), message="此邮箱已注册")
                ],
            },
        }

    def validate_password_confirm(self, value):
        if value != self.initial_data["password"]:
            raise serializers.ValidationError("两次输入的密码不一致!")
        return value

    def validate_mobile(self, value):
        all_mobile = [i.mobile for i in User.objects.all()]
        if value in all_mobile:
            raise serializers.ValidationError("该手机号已经注册")
        return value

    def validate_email(self, value):
        all_email = [i.email for i in User.objects.all()]
        if value in all_email:
            raise serializers.ValidationError("该邮箱已经注册")
        return value

    def create(self, validated_data):
        validated_data.pop("password_confirm")
        return User.objects.create_user(**validated_data)


class ChangePasswordSerializer(serializers.Serializer):
    old_password = serializers.CharField(required=True)
    new_password = serializers.CharField(required=True)

    def validate_old_password(self, value):
        user = self.context["request"].user
        if not check_password(value, user.password):
            raise serializers.ValidationError("旧密码不正确")
        return value

    def validate_new_password(self, value):
        if len(value) < 6:
            raise serializers.ValidationError("密码长度必须大于或等于6个字符")
        return value

    def save(self, **kwargs):
        password = self.validated_data["new_password"]
        self.context["request"].user.set_password(password)
        self.context["request"].user.save()
