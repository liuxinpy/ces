from rest_framework import serializers
from django.core.exceptions import ValidationError

from .models import ScriptManager, ScriptArgs, ScriptLog, ScriptModule, ScriptCrontabTask


class ScriptsManagerSerializer(serializers.ModelSerializer):
    args = serializers.SerializerMethodField()

    class Meta:
        model = ScriptManager
        fields = (
            'id', 'name', 'project', 'ssh_url', 'commit', 'branch', 'create_user_name', 'update_user_name', 'args',
            'module', 'is_deleted',
            'create_time', 'update_time')

    def get_args(self, obj):
        script_args = ScriptArgs.objects.filter(script=obj, is_deleted=0)
        return ScriptArgsSerializer(script_args, many=True).data

    def validate_ssh_url(self, value: str):
        conditions = [
            value.startswith('https'),
            value.split('//')[1].split('/')[1] == 'testcode'
        ]

        if not all(conditions):
            raise serializers.ValidationError(
                "必须是git@开头，和testcode仓库下的项目的ssh地址")

        return value


class ScriptArgsSerializer(serializers.ModelSerializer):
    class Meta:
        model = ScriptArgs
        fields = "__all__"


class ScriptLogSerializer(serializers.ModelSerializer):
    class Meta:
        model = ScriptLog
        fields = "__all__"


class ScriptModuleSerializer(serializers.ModelSerializer):
    class Meta:
        model = ScriptModule
        fields = "__all__"


class ScriptCrontabTaskSerializer(serializers.ModelSerializer):
    class Meta:
        model = ScriptCrontabTask
        fields = "__all__"
        extra_kwargs = {
            'create_user_name': {'required': False},
            'update_user_name': {'required': False},
        }
