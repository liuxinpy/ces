from drf_writable_nested import WritableNestedModelSerializer
from rest_framework import serializers

from .models import (
    CallbackInterfaces,
    ConditionLogic,
    HeaderCondition,
    QueryCondition,
    BodyCondition,
)


class HeaderConditionSerializer(serializers.ModelSerializer):
    type_name = serializers.SerializerMethodField()

    class Meta:
        model = HeaderCondition
        fields = "__all__"

    def get_type_name(self, obj):
        # 返回你想要的字符串值
        return "Header_type"


class QueryConditionSerializer(serializers.ModelSerializer):
    type_name = serializers.SerializerMethodField()

    class Meta:
        model = QueryCondition
        fields = "__all__"

    def get_type_name(self, obj):
        # 返回你想要的字符串值
        return "Query_type"


class BodyConditionSerializer(serializers.ModelSerializer):
    type_name = serializers.SerializerMethodField()

    class Meta:
        model = BodyCondition
        fields = "__all__"

    def get_type_name(self, obj):
        # 返回你想要的字符串值
        return "Body_type"


class ConditionLogicSerializer(serializers.ModelSerializer):
    class Meta:
        model = ConditionLogic
        fields = "__all__"

    def validate(self, data):
        # 获取上下文中的路径参数
        pk = self.context.get("pk")

        # 如果我们在更新现有实例，确保我们不计算当前实例
        if pk:
            existing = ConditionLogic.objects.filter(
                callback_interface_id=self.instance.callback_interface_id, status=True
            ).exclude(pk=pk)
        else:
            callback_interface_id = data.get("callback_interface")
            existing = ConditionLogic.objects.filter(
                callback_interface_id=callback_interface_id, status=True
            )

        if existing.exists() and data.get("status") == True:
            raise serializers.ValidationError(
                "已经存在一个状态为 'True' 的 ConditionLogic 实例与此 CallbackInterface 关联。"
            )

        return data


class ConditionLogicRetrieveSerializer(WritableNestedModelSerializer):
    Header_logics = HeaderConditionSerializer(many=True, required=False)
    Query_logics = QueryConditionSerializer(many=True, required=False)
    Body_logics = BodyConditionSerializer(many=True, required=False)

    class Meta:
        model = ConditionLogic
        fields = "__all__"

    # def create(self, validated_data):
    #     header_conditions_data = validated_data.pop('header_conditions', [])
    #     query_conditions_data = validated_data.pop('query_conditions', [])
    #     body_conditions_data = validated_data.pop('body_conditions', [])
    #
    #     condition_logic = ConditionLogic.objects.create(**validated_data)
    #
    #     for header_condition_data in header_conditions_data:
    #         HeaderCondition.objects.create(logic=condition_logic, **header_condition_data)
    #
    #     for query_condition_data in query_conditions_data:
    #         QueryCondition.objects.create(logic=condition_logic, **query_condition_data)
    #
    #     for body_condition_data in body_conditions_data:
    #         BodyCondition.objects.create(logic=condition_logic, **body_condition_data)
    #
    #     return condition_logic


class CallbackInterfacesSerializer(serializers.ModelSerializer):
    class Meta:
        model = CallbackInterfaces
        fields = "__all__"


class CallbackInterfacesRetrieveSerializer(WritableNestedModelSerializer):
    condition_logic = serializers.SerializerMethodField()

    class Meta:
        model = CallbackInterfaces
        fields = [
            "id",
            "name",
            "path",
            "method",
            "medium",
            "condition_logic",
            "feishu_host",
            "feishu_secret",
        ]

    def get_condition_logic(self, obj):
        condition_logic_data = obj.condition_logic.all().values(
            "id", "name", "status", "create_time"
        )
        return condition_logic_data
