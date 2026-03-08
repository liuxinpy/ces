from rest_framework import serializers

from .models import ProcessManagementRecord, ProcessReport


class ProcessManagementRecordSerializer(serializers.ModelSerializer):
    tester_name = serializers.SerializerMethodField()
    system = serializers.SerializerMethodField()

    class Meta:
        model = ProcessManagementRecord
        fields = [
            "id",
            "name",
            "create_time",
            "sign",
            "tester_name",
            "project_key",
            "work_item_type_key",
            "rules",
            "system",
        ]
        extra_kwargs = {"tester": {"required": False}}

    def get_tester_name(self, obj):
        tester_name = obj.tester.username
        return tester_name

    def get_system(self, obj):
        relation_ship = [
            {'value': 'k5mohnj8x', 'label': '平台运营领域'},
            {'value': 'e4dclvp1d', 'label': '客服营销领域'},
            {'value': '0_ou1q78d', 'label': '渠道联运领域'},
            {'value': 'yg82jkbua', 'label': '用户运营1号玩家'},
            {'value': 'x7rk7w37o', 'label': '广告投放领域'},
            {'value': 'krt1w8pb1', 'label': '大数据管理中台'},
            {'value': '9uvcz4qai', 'label': '数字化办公领域'},
            {'value': '6yyuyw0w8', 'label': '研发基础设施中台'},
        ]

        data = obj.rules

        for item in data:
            if item.get("param_key") == "field_26e4bb":
                for i in relation_ship:
                    if item.get("value")[0] == i.get('value'):
                        return i.get('label')

        return None


class ProcessReportSerializer(serializers.ModelSerializer):
    class Meta:
        model = ProcessReport
        fields = "__all__"
