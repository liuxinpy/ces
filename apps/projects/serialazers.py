from rest_framework import serializers
from .models import Project, InterFace, TestEnvi, InterfaceModule
from testplans.models import TestStep


class ProjectSerializers(serializers.ModelSerializer):
    class Meta:
        model = Project
        fields = "__all__"


class ProjectDetailSerializers(serializers.ModelSerializer):
    class Meta:
        model = Project
        fields = ["id", "name", "leader", "info", "bugs", "create_time"]


class NestTestStepSerializers(serializers.ModelSerializer):
    name = serializers.CharField(source='title')

    class Meta:
        model = TestStep
        fields = ["id", "name"]


class InterFaceSerializers(serializers.ModelSerializer):
    # children = serializers.SerializerMethodField()

    class Meta:
        model = InterFace
        fields = ["id", "name", "method", "url", "type", "project", "module", "create_user_name", "update_user_name",
                  "create_time", "update_time", "steps"]

    create_user_name = serializers.CharField(required=False, allow_blank=True)
    update_user_name = serializers.CharField(required=False, allow_blank=True)

    def get_children(self, obj):
        steps = TestStep.objects.filter(interface=obj)
        return NestTestStepSerializers(steps, many=True).data


class TestEnviSerializers(serializers.ModelSerializer):
    class Meta:
        model = TestEnvi
        fields = "__all__"


class InterfaceModuleSerializers(serializers.ModelSerializer):
    children = serializers.SerializerMethodField()
    total = serializers.SerializerMethodField()

    class Meta:
        model = InterfaceModule
        fields = ["id", "name", "create_user_name", "update_user_name", "create_time", "update_time", "project",
                  "children","total"]

    def get_children(self, obj):
        interfaces = InterFace.objects.filter(module=obj)
        project_interfaces = []
        external_interfaces = []

        for interface in interfaces:
            serialized_interface = InterFaceSerializers(interface).data
            if serialized_interface['type'] == '1':
                project_interfaces.append(serialized_interface)
            elif serialized_interface['type'] == '2':
                external_interfaces.append(serialized_interface)

        return [
            {
                "id": "1",
                "name": "项目接口",
                "children": project_interfaces,
                "type": "1",
                "module": obj.id
            },
            {
                "id": "2",
                "name": "外部接口",
                "children": external_interfaces,
                "type": "2",
                "module": obj.id
            }
        ]

    def get_total(self, obj: InterfaceModule):
        return obj.interfaces.count()
