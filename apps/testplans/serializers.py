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

from croniter import croniter
from rest_framework import serializers

from projects.serialazers import NestTestStepSerializers
from .models import (
    TestStep,
    UploadFile,
    TestSceneData,
    TestScene,
    TestPlan,
    CrontabTask,
    SuperJacocoReportUser, ClassDetail, SonarReportRecord, SonarProjectArea, AreaBugSummary, LokiMeegoStory
)


class TestStepSerializers(serializers.ModelSerializer):
    class Meta:
        model = TestStep
        fields = "__all__"

    create_user_name = serializers.CharField(required=False, allow_blank=True)
    update_user_name = serializers.CharField(required=False, allow_blank=True)


class TestStepRetrieveSerializer(serializers.ModelSerializer):
    """测试步骤详情序列化器"""

    class Meta:
        model = TestStep
        fields = "__all__"
        depth = 1


class UploadFieldSerializer(serializers.ModelSerializer):
    path = serializers.CharField(source="file.path", read_only=True)

    class Meta:
        model = UploadFile
        fields = "__all__"


class NestStepSerializer(serializers.Serializer):
    id = serializers.IntegerField()
    title = serializers.CharField()


class TestSceneSerializer(serializers.ModelSerializer):
    stepInfo = NestTestStepSerializers(source="steps", read_only=True, many=True)

    class Meta:
        model = TestScene
        # fields = ['id','name','project','step']
        fields = "__all__"
        # depth = 1

    create_user_name = serializers.CharField(required=False, allow_blank=True)
    update_user_name = serializers.CharField(required=False, allow_blank=True)


class TestSceneDataSerializer(serializers.ModelSerializer):
    stepInfo = NestStepSerializer(source="step", read_only=True)

    class Meta:
        model = TestSceneData
        fields = "__all__"


class TestPlanSerializer(serializers.ModelSerializer):
    class Meta:
        model = TestPlan
        fields = "__all__"


class CrontabTaskSerializer(serializers.ModelSerializer):
    class Meta:
        model = CrontabTask
        fields = "__all__"

    def validate_rule(self, value):
        # 在这里添加您的cron表达式验证逻辑
        if not croniter.is_valid(value):
            raise serializers.ValidationError("无效的cron表达式")
        return value


class SuperJacocoReportUserSerializer(serializers.ModelSerializer):
    class Meta:
        model = SuperJacocoReportUser
        fields = "__all__"

    def to_representation(self, instance):
        representation = super().to_representation(instance)
        block_class_data = representation.get('blockClass', [])
        if isinstance(block_class_data, list):
            # Convert back to original format
            block_class_data = [item.replace('src/main/java/', '').replace('/', '.') for item in block_class_data]
            representation['blockClass'] = block_class_data
        return representation

    def validate_blockClass(self, value):
        if not isinstance(value, list):
            raise serializers.ValidationError("blockClass must be a list.")
        return value


class ClassDetailSerializer(serializers.ModelSerializer):
    class Meta:
        model = ClassDetail
        fields = ['file_path', 'ncloc', 'lines', 'class_count']


class SonarReportSerializer(serializers.ModelSerializer):
    classes = ClassDetailSerializer(many=True)

    class Meta:
        model = SonarReportRecord
        fields = ['project', 'bugs', 'code_smells', 'coverage', 'duplicated_lines_density', 'ncloc',
                  'reliability_rating', 'security_rating', 'sqale_index', 'sqale_rating', 'vulnerabilities', 'date',
                  'classes']


class SonarProjectAreaSerializer(serializers.ModelSerializer):
    projects = serializers.SerializerMethodField()

    class Meta:
        model = SonarProjectArea
        fields = ['id', 'name', 'projects']

    def get_projects(self, obj):
        projects = SonarReportRecord.objects.filter(area=obj)
        return SonarReportSerializer(projects, many=True).data


class AreaBugSummarySerializer(serializers.ModelSerializer):
    class Meta:
        model = AreaBugSummary
        fields = "__all__"


class LokiMeegoStorySerializer(serializers.ModelSerializer):
    class Meta:
        model = LokiMeegoStory
        fields = "__all__"
