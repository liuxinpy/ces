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
from rest_framework.routers import DefaultRouter

from . import views

route = DefaultRouter()
route.register("test_steps", views.TestStepViewSet)
route.register("upload", views.UploadViewSet)
route.register("test_scenes", views.TestSceneViewSet)
route.register("test_scene_steps", views.TestSceneDataViewSet)
route.register("test_plans", views.TestPlanViewSet)
route.register("crontab_tasks", views.CronTabTasksViewSet)
route.register("jacoco_reporter", views.SuperJacocoReportUserViewSet)
route.register("sonar_record", views.SonarProjectRecordViewSets)
route.register("sonar_area", views.SonarAreaViewSet)
route.register("area_bug_summary", views.AreaBugSummaryViewSet)
route.register("loki_story", views.LokiMeegoStoryViewSet)

urlpatterns = [
    path(
        "destory_story/",
        views.destroy_story,
        name="destory_story",
    ),
    path(
        "destroy_issue/",
        views.destroy_issue,
        name="destroy_issue"
    )
    # 其他视图的 URL 配置
]
urlpatterns += route.urls
