from rest_framework.routers import DefaultRouter

from . import views

route = DefaultRouter()
route.register("CallbackInterfaces", views.CallbackInterfacesViewSets)
route.register("ConditionLogic", views.ConditionLogicViewSets)
route.register("HeaderCondition", views.HeaderConditionViewSets)
route.register("QueryCondition", views.QueryConditionViewSets)
route.register("BodyCondition", views.BodyConditionViewSets)

urlpatterns = route.urls
