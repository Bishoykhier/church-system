from django.contrib.auth import get_user_model
from rest_framework import serializers

from accounts.models import LoginChallenge

PASSWORD_MAX_LENGTH = 128


def _password_field():
    return serializers.CharField(max_length=PASSWORD_MAX_LENGTH, trim_whitespace=False)


class LoginSerializer(serializers.Serializer):
    identifier = serializers.CharField(max_length=254)
    password = _password_field()
    client = serializers.ChoiceField(choices=LoginChallenge.Client.choices)


class VerifySerializer(serializers.Serializer):
    challenge = serializers.UUIDField()
    code = serializers.RegexField(r"^\d{6}$")


class PasswordChangeSerializer(serializers.Serializer):
    current_password = _password_field()
    new_password = _password_field()


class PasswordResetSerializer(serializers.Serializer):
    email = serializers.EmailField()


class PasswordResetConfirmSerializer(serializers.Serializer):
    uid = serializers.CharField(max_length=64)
    token = serializers.CharField(max_length=128)
    new_password = _password_field()


class EmailChangeSerializer(serializers.Serializer):
    password = _password_field()
    new_email = serializers.EmailField()


class EmailChangeConfirmSerializer(serializers.Serializer):
    token = serializers.CharField(max_length=512)


class MeSerializer(serializers.ModelSerializer):
    class Meta:
        model = get_user_model()
        fields = ["id", "email", "username", "role", "is_publisher", "status", "church"]
        read_only_fields = fields
