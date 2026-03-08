from rest_framework.routers import DefaultRouter

from . import views

route = DefaultRouter()
route.register("records", views.RecordViewSet)
urlpatterns = route.urls
