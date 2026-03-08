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

from django.shortcuts import render
from rest_framework_simplejwt.views import TokenRefreshView, TokenObtainPairView
from rest_framework.viewsets import ModelViewSet
from rest_framework import viewsets, generics
from rest_framework.permissions import IsAuthenticated

from .serializers import (
    LoginSerializer,
    RefreshSerializer,
    UserRegisterSerializer,
    UserSerializer,
    ChangePasswordSerializer,
)
from .models import User
from .permissons import OnlySuperUserCan
from .pagenations import FreeStyleResultsSetPagination


# Create your views here.


class LoginView(TokenObtainPairView):
    serializer_class = LoginSerializer


class RefreshView(TokenRefreshView):
    serializer_class = RefreshSerializer


class UserRegisterView(generics.CreateAPIView):
    serializer_class = UserRegisterSerializer


class UserViewSet(ModelViewSet):
    queryset = User.objects.all()
    serializer_class = UserSerializer
    permission_classes = [IsAuthenticated, OnlySuperUserCan]
    pagination_class = FreeStyleResultsSetPagination


class ChangePasswordView(generics.UpdateAPIView):
    serializer_class = ChangePasswordSerializer
    permission_classes = (IsAuthenticated,)

    def get_object(self, queryset=None):
        return self.request.user
