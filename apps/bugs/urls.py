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
route.register("bugs", views.BugsViewSet)
route.register("blogs", views.BugHandleViewSet)
urlpatterns = route.urls
