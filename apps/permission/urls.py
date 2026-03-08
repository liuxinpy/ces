from rest_framework.routers import DefaultRouter

from . import views

route = DefaultRouter()
route.register("menu", views.MenuViewSet)
route.register("permissions", views.PermissionViewSet)
urlpatterns = route.urls
