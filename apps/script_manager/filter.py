import django_filters
from .models import ScriptManager, ScriptModule, ScriptCrontabTask, ScriptArgs


class ScriptFilterSet(django_filters.FilterSet):
    class Meta:
        model = ScriptManager
        fields = {
            'module': ['exact'],
        }


class ModuleFilterSet(django_filters.FilterSet):
    class Meta:
        model = ScriptModule
        fields = {
            'project': ['exact']
        }


class ScriptCrontabFilterSet(django_filters.FilterSet):
    class Meta:
        model = ScriptCrontabTask
        fields = {
            'module': ['exact']
        }


class ArgsFileterSet(django_filters.FilterSet):
    class Meta:
        model = ScriptArgs
        fields = {
            'module':['exact']
        }
