"""aotu_test URL Configuration

The `urlpatterns` list routes URLs to views. For more information please see:
    https://docs.djangoproject.com/en/3.2/topics/http/urls/
Examples:
Function views
    1. Add an import:  from my_app import views
    2. Add a URL to urlpatterns:  path('', views.home, name='home')
Class-based views
    1. Add an import:  from other_app.views import Home
    2. Add a URL to urlpatterns:  path('', Home.as_view(), name='home')
Including another URLconf
    1. Import the include() function: from django.urls import include, path
    2. Add a URL to urlpatterns:  path('blog/', include('blog.urls'))
"""

from django.contrib import admin
from django.http import HttpResponse
from django.urls import path, include, re_path
from rest_framework.permissions import IsAuthenticated
from rest_framework_simplejwt.views import TokenVerifyView

from drf_yasg.views import get_schema_view as get_s_view
from drf_yasg import openapi

swg_view = get_s_view(
    openapi.Info(
        title="ck15接口自动化测试平台",
        description="一个教学项目",
        default_version="1.0",
    ),
    public=True,
    permission_classes=[
        IsAuthenticated,
    ],
)


def home_view(request):
    return HttpResponse("Welcome to the home page!")


urlpatterns = [
    path('', home_view, name='home'),
    path("admin/", admin.site.urls),
    path("rest/", include("rest_framework.urls")),
    path("", include("users.urls")),
    path("verify/", TokenVerifyView.as_view()),
    path("", include("projects.urls")),
    path("", include("testplans.urls")),
    path("", include("reports.urls")),
    path("", include("bugs.urls")),
    path("", include("permission.urls")),
    re_path(
        r"^swagger(?P<format>\.json|\.yml|.yaml)$",
        swg_view.without_ui(),
        name="swg-json",
    ),
    re_path(r"^swagger/$", swg_view.with_ui(), name="swg-ui"),
    re_path(r"^redoc/$", swg_view.with_ui("redoc")),
    path("", include("Game_circle.urls")),
    path("", include("CallbackInterfaces.urls")),
    path("", include("medium.urls")),
    path("", include("process_management.urls")),
    path("", include("script_manager.urls"))
]
