from rest_framework import serializers

from .models import GameCircle


class GameCircleSerializer(serializers.ModelSerializer):

    class Meta:
        model = GameCircle
        fields = "__all__"
