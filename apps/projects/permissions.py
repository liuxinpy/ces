from rest_framework.permissions import BasePermission

from permission.models import Permission
from users.models import User


class UserPermissions(BasePermission):

    def has_permission(self, request, view):
        # if self.project is None:
        #     raise ValueError('请在视图集中定义project属性')
        if request.user.is_superuser:
            return True
        if (
            User.objects.filter(pk=request.user.id)
            .first()
            .permisson_tester.all()
            .filter(menu__routers="allProject")
        ):
            id = view.kwargs.get("pk")
            if view.action == "list" or "sonar":
                return True
            if view.action == "retrieve":
                retrieve_permission = (
                    User.objects.filter(pk=request.user.id)
                    .first()
                    .permisson_tester.all()
                    .filter(menu__routers="allProject", project_id=id)
                    .filter(retrieve_permission=True)
                )
                return retrieve_permission
            for i in [
                k for k, v in Permission.__dict__.items() if k.endswith("_permission")
            ]:
                if request.method.lower() in i:
                    allow = eval(
                        f"User.objects.filter(pk=request.user.id).first().permisson_tester.all().filter(menu__routers='allProject').filter({i}=True)"
                    )
                    if id in [str(i.project_id) for i in allow]:
                        return True

    def has_object_permission(self, request, view, obj):
        # if self.project is None:
        #     raise ValueError('请在视图集中定义project属性')
        if request.user.is_superuser:
            return True
        if request.method in ("GET", "HEAD", "OPTIONS"):
            if view.action == "retrieve":
                id = view.kwargs.get("pk")
                retrieve_permission = (
                    User.objects.filter(pk=request.user.id)
                    .first()
                    .permisson_tester.all()
                    .filter(menu__routers="allProject", project_id=id)
                    .filter(retrieve_permission=True)
                )
                return retrieve_permission
            return True
        else:
            for i in (
                "post_permission",
                "put_or_patch_permission",
                "delete_permission",
            ):
                # 需要判断用户是否有该project的增删改查权限，而不是判断是否有allproject的增删改查权限
                if request.method.lower() in i:
                    allow = eval(
                        f"User.objects.filter(pk=request.user.id).first().permisson_tester.all().filter(menu__routers='allProject').filter({i}=True)"
                    )
                    return allow
