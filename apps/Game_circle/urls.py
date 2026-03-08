from django.urls import path
from rest_framework.routers import DefaultRouter

from . import views

route = DefaultRouter()
route.register("game_circle", views.GameCircleViewSet)

# 获取DefaultRouter生成的URL模式
router_urls = route.urls

# 为每个URL模式添加路径补全兼容的重定向规则
urlpatterns = [
    *router_urls,  # 添加DefaultRouter生成的URL模式
    path(
        "game_circle/",
        views.GameCircleViewSet.as_view({"get": "list"}),
        name="game-circle-list",
    ),  # 添加重定向规则
]
