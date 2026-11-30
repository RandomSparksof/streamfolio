from rest_framework import serializers
from django.contrib.auth.password_validation import validate_password
from django.contrib.auth import get_user_model
from .models import WatchHistory

User = get_user_model()


class UserSerializer(serializers.ModelSerializer):
    class Meta:
        model = User
        fields = ['id', 'username', 'email', 'password']
        extra_kwargs = {'password': {'write_only': True, 'trim_whitespace': False}}

    def validate_password(self, value):
        validate_password(value)
        return value

    def update(self, instance, validated_data):
        password = validated_data.pop("password", None)
        if password is not None:
            instance.set_password(password)
        return super().update(instance, validated_data)

    def create(self, validated_data):
        return User.objects.create_user(**validated_data)


class WatchHistorySerializer(serializers.ModelSerializer):
    username = serializers.CharField(source='user.username', read_only=True)

    class Meta:
        model = WatchHistory
        read_only_fields = ['user']
        fields = [
            'id',
            'user',
            'username',
            'title',
            'service_name',
            'watched_at',
            'content_type',
            'reaction',
            'rating',
            'notes',
            'genre',
            'mood',
            'recommended_by',
            'would_recommend',
            'watch_later',
            'status',
            'season',
            'episode',
            'resume_minutes',
        ]

    def validate(self, attrs):
        if attrs.get("status"):
            attrs["watch_later"] = attrs["status"] == "planned"
        elif "watch_later" in attrs and self.instance and self.instance.status:
            if attrs["watch_later"] != self.instance.watch_later:
                attrs["status"] = "planned" if attrs["watch_later"] else "watched"
        return attrs
