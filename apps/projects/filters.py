from django_filters import rest_framework as filters
from .models import InterFace


from django_filters import rest_framework as filters
from .models import InterFace

class InterFacesFilterSet(filters.FilterSet):
    module = filters.NumberFilter(field_name="module__id", lookup_expr='exact')
    type = filters.CharFilter(field_name="type", lookup_expr='exact')

    class Meta:
        model = InterFace
        fields = ["type", "project", "module"]
