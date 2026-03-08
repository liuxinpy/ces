from rest_framework.routers import DefaultRouter

from . import views

route = DefaultRouter()
route.register(r"medium", views.MediumViewSet)
urlpatterns = route.urls
