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

from rest_framework.routers import DefaultRouter

from . import views

route = DefaultRouter()
route.register("projects", views.ProjectViewSet)
route.register("interfaces", views.InterFaceViewSet)
route.register("test_envs", views.TestEnviViewSet)
route.register("module",views.InterfaceModuleViewSet)
urlpatterns = route.urls
