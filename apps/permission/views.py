from django.db import connection

from rest_framework.exceptions import ValidationError
from rest_framework.viewsets import ModelViewSet
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response

from .models import Menu, Permission
from .permissons import OnlySuperUserCan
from .serializers import MenuSerializer, PermissionSerializer
from users.models import User
from projects.models import Project
from .pagenations import FreeStyleResultsSetPagination


class MenuViewSet(ModelViewSet):
    queryset = Menu.objects.all()
    serializer_class = MenuSerializer
    permission_classes = [IsAuthenticated, OnlySuperUserCan]
    pagination_class = FreeStyleResultsSetPagination
    filterset_fields = ("routers",)

    def perform_create(self, serializer):
        serializer.save(
            create_by=self.request.user.username, update_by=self.request.user.username
        )


class PermissionViewSet(ModelViewSet):
    queryset = Permission.objects.all().order_by("-create_time")
    serializer_class = PermissionSerializer
    permission_classes = [IsAuthenticated, OnlySuperUserCan]
    filterset_fields = ("tester", "menu", "project")
    pagination_class = FreeStyleResultsSetPagination

    def perform_create(self, serializer):
        name = self.request.data.get("tester")
        pro = self.request.data.get("project")
        menu = self.request.data.get("menu")
        tester = User.objects.filter(pk=name).first()
        project = Project.objects.filter(pk=pro).first()
        menu = Menu.objects.filter(pk=menu).first()
        if (name, pro, menu):
            validate_query_set = self.queryset.filter(
                tester=name, project=pro, menu=menu
            )
            if validate_query_set:
                raise ValidationError("'tester','project','menu'等字段联合唯一")

        if tester:
            if (
                self.request.data.get("menu")
                == Menu.objects.filter(routers="allproject").first().id
            ):
                serializer.save(
                    get_permission=True,
                    tester=tester,
                    project=project,
                    menu=menu,
                    create_by=self.request.user.username,
                )
            else:
                serializer.save(
                    tester=tester,
                    project=project,
                    menu=menu,
                    create_by=self.request.user.username,
                )

        else:
            raise ValidationError(f"tester为必传字段")

    def perform_update(self, serializer):
        name = self.request.data.get("tester")
        pro = self.request.data.get("project")
        menus = self.request.data.get("menu")
        tester = (
            User.objects.filter(pk=name).first()
            if isinstance(name, int)
            else User.objects.filter(username=name).first()
        )
        project = (
            Project.objects.filter(pk=pro).first()
            if isinstance(pro, int)
            else Project.objects.filter(name=pro).first()
        )
        menu = (
            Menu.objects.filter(pk=menus).first()
            if isinstance(menus, int)
            else Menu.objects.filter(routers=menus).first()
        )
        if (
            self.request.data.get("menu")
            == Menu.objects.filter(routers="allproject").first().id
            or "allproject"
        ):
            serializer.save(
                tester=tester,
                project=project,
                menu=menu,
                get_permission=True,
                update_by=self.request.user.username,
            )
        else:
            instance = self.get_object()
            self.request.data["name"] = instance.tester_id
            self.request.data["project"] = instance.project_id
            self.request.data["menu"] = instance.menu_id
            serializer = self.get_serializer(instance, data=self.request.data)
            serializer.is_valid(raise_exception=True)
            serializer.save(
                tester=tester,
                project=project,
                menu=menu,
                update_by=self.request.user.username,
            )

    # def perform_destroy(self, instance):
    #     with connection.cursor() as cursor:
    #         cursor.execute(f"delete from tb_permissons where id ={instance.id}")
