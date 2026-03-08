from django.shortcuts import render
from django_filters import OrderingFilter

# Create your views here.
# views.py
from rest_framework import viewsets, status
from rest_framework.filters import SearchFilter
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response

from projects.models import Project
from .models import Medium
from .serializers import MediumSerializer


class MediumViewSet(viewsets.ModelViewSet):
    queryset = Medium.objects.all()
    serializer_class = MediumSerializer

    permission_classes = (IsAuthenticated,)

    def create(self, request, *args, **kwargs):
        user = request.user  # 获取当前用户实例
        project_data = {
            "name": request.data.get("name"),
            "leader": request.data.get("leader"),
            "is_related_medium": True,
        }
        # 创建 Project 对象
        project = Project.objects.create(
            name=project_data["name"],
            leader=project_data["leader"],
            is_related_medium=True,
        )
        project_id = project.id  # 获取新创建的 Project 对象的 id
        medium_data = {
            "name": request.data.get("name"),
            "leader": request.data.get("leader"),
            "leader_id": user.id,  # 或者使用 leader_id=user
            "project_id": project_id,
        }
        medium_serializer = self.get_serializer(data=medium_data)
        medium_serializer.is_valid(raise_exception=True)
        medium_instance = medium_serializer.save()
        return Response(medium_serializer.data, status=status.HTTP_201_CREATED)

    def perform_update(self, serializer):
        instance = self.get_object()
        project_instance = Project.objects.get(pk=self.request.data["project_id"])
        self.request.data["leader_id"] = self.request.user
        self.request.data["project_id"] = project_instance
        for key, value in self.request.data.items():
            setattr(instance, key, value)
        instance.save()

    def perform_destroy(self, instance):
        project_ins = instance.project_id

        project_ins.delete()
        super().perform_destroy(instance)
