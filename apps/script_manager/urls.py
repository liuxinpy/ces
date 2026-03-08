from rest_framework.routers import DefaultRouter
from . import views

route = DefaultRouter()
route.register("script_upload", views.ScriptsManagerViewSet)
route.register('script_args', views.ScriptArgsViewSet)
route.register('script_log', views.ScriptLogViewSet)
route.register('script_module', views.ScriptModuleViewSet)
route.register('scripts_crontabTask',views.ScriptCrontabTaskVieSet)
urlpatterns = route.urls
