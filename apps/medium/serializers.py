from rest_framework import serializers

from users.serializers import UserSerializer
from .models import Medium
import json


class MediumSerializer(serializers.ModelSerializer):
    class Meta:
        model = Medium
        fields = "__all__"
