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

from django.urls import path
from . import views
from rest_framework.routers import DefaultRouter

urlpatterns = [
    path("users/login/", views.LoginView.as_view(), name="login"),
    path("users/token/refresh/", views.RefreshView.as_view(), name="token_refresh"),
    path("users/register/", views.UserRegisterView.as_view(), name="user-register"),
    path("users/", views.UserViewSet.as_view({"get": "list"}), name="user-list"),
    path(
        "change-password/", views.ChangePasswordView.as_view(), name="change_password"
    ),
]
# route = DefaultRouter()
# route.register('token/', views.LoginView)
# route.register('refresh/', views.RefreshView)
# urlpatterns += route.urls
