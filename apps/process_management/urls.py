from rest_framework.routers import DefaultRouter

from . import views

route = DefaultRouter()

route.register("ProcessManagementRecord", views.ProcessManagementRecordViewSet)
route.register("ProcessReportViewSet", views.ProcessReportViewSet)
urlpatterns = route.urls
