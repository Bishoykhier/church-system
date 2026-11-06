from django.contrib.auth import get_user_model
from django.utils.translation import gettext_lazy as _
from rest_framework import serializers

from accounts.models import normalize_identifier
from accounts.serializers import PASSWORD_MAX_LENGTH
from joining.models import JoinRequest
from joining.services import possible_duplicates
from register.models import Person
from register.serializers import PHONE_VALIDATOR, PersonListSerializer, validate_adult

User = get_user_model()


def active_vouchers(church):
    """Who can be named: active priests and servants with a record and recorded consent."""
    return (
        User.objects.for_church(church)
        .filter(
            status=User.Status.ACTIVE,
            role__in=(User.Role.SERVANT, User.Role.PRIEST),
            person__isnull=False,
            consents__isnull=False,
        )
        .distinct()
    )


class _ApplicantSerializer(serializers.Serializer):
    name_ar = serializers.CharField(max_length=200, required=False, allow_blank=True)
    name_en = serializers.CharField(max_length=200, required=False, allow_blank=True)
    date_of_birth = serializers.DateField()
    gender = serializers.ChoiceField(
        choices=Person.Gender.choices, required=False, allow_blank=True
    )
    phone = serializers.CharField(
        max_length=30, required=False, allow_blank=True, validators=[PHONE_VALIDATOR]
    )
    address = serializers.CharField(max_length=500, required=False, allow_blank=True)

    def validate_date_of_birth(self, value):
        return validate_adult(value)

    def validate(self, data):
        if not data.get("name_ar") and not data.get("name_en"):
            raise serializers.ValidationError(_("Give a name in Arabic or English."))
        return data


class _ConsentMixin(serializers.Serializer):
    consent_version = serializers.IntegerField()

    def validate_consent_version(self, value):
        if value != self.context["wording"].version:
            raise serializers.ValidationError(_("Please read and accept the current wording."))
        return value


class _VoucherMixin(serializers.Serializer):
    voucher = serializers.PrimaryKeyRelatedField(queryset=User.objects.none())

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["voucher"].queryset = active_vouchers(self.context["church"])


class _EmailField(serializers.EmailField):
    def to_internal_value(self, data):
        return normalize_identifier(super().to_internal_value(data))


class JoinRequestCreateSerializer(_VoucherMixin, _ConsentMixin, _ApplicantSerializer):
    email = _EmailField()


class AssistedRequestSerializer(_VoucherMixin, _ConsentMixin, _ApplicantSerializer):
    email = _EmailField(required=False, allow_null=True)
    paper_consent_recorded = serializers.BooleanField()

    def validate_paper_consent_recorded(self, value):
        if value is not True:
            raise serializers.ValidationError(_("Record the signed paper form first."))
        return value

    def validate_email(self, value):
        if value and User.objects.filter(email=value).exists():
            raise serializers.ValidationError(_("This email already has an account."))
        return value


class ReassignSerializer(_VoucherMixin):
    pass


class TokenSerializer(serializers.Serializer):
    token = serializers.CharField(max_length=128)


class InvitationCreateSerializer(serializers.Serializer):
    email = _EmailField()
    name_ar = serializers.CharField(max_length=200, required=False, allow_blank=True)
    name_en = serializers.CharField(max_length=200, required=False, allow_blank=True)

    def validate_email(self, value):
        if User.objects.filter(email=value).exists():
            raise serializers.ValidationError(_("This email already has an account."))
        return value


class InvitationAcceptSerializer(_ConsentMixin, _ApplicantSerializer):
    password = serializers.CharField(max_length=PASSWORD_MAX_LENGTH, trim_whitespace=False)


class VoucherOptionSerializer(serializers.ModelSerializer):
    """What anyone with the church link sees of priests and servants: names only."""

    name_ar = serializers.CharField(source="person.name_ar")
    name_en = serializers.CharField(source="person.name_en")

    class Meta:
        model = User
        fields = ["id", "name_ar", "name_en"]
        read_only_fields = fields


class MyRequestSerializer(serializers.ModelSerializer):
    """An applicant's view of their own form, through their private link."""

    class Meta:
        model = JoinRequest
        fields = [
            "status",
            "name_ar",
            "name_en",
            "date_of_birth",
            "gender",
            "phone",
            "email",
            "address",
            "created_at",
            "expires_at",
        ]
        read_only_fields = fields


class VouchingRowSerializer(serializers.ModelSerializer):
    """Enough for a priest or servant to recognise someone, and no more."""

    class Meta:
        model = JoinRequest
        fields = ["id", "name_ar", "name_en", "date_of_birth", "phone", "expires_at"]
        read_only_fields = fields


class _VoucherNameMixin(serializers.Serializer):
    voucher_name = serializers.SerializerMethodField()

    def get_voucher_name(self, request):
        person = Person.objects.filter(user_id=request.voucher_id).first()
        return str(person) if person else ""


class OfficeListSerializer(_VoucherNameMixin, serializers.ModelSerializer):
    class Meta:
        model = JoinRequest
        fields = [
            "id",
            "name_ar",
            "name_en",
            "status",
            "assisted",
            "voucher",
            "voucher_name",
            "expires_at",
        ]
        read_only_fields = fields


class OfficeDetailSerializer(_VoucherNameMixin, serializers.ModelSerializer):
    possible_duplicates = serializers.SerializerMethodField()

    class Meta:
        model = JoinRequest
        fields = [
            "id",
            "name_ar",
            "name_en",
            "date_of_birth",
            "gender",
            "phone",
            "email",
            "address",
            "status",
            "assisted",
            "voucher",
            "voucher_name",
            "vouched_by",
            "vouched_at",
            "decided_by",
            "decided_at",
            "expires_at",
            "possible_duplicates",
        ]
        read_only_fields = fields

    def get_possible_duplicates(self, request):
        return PersonListSerializer(possible_duplicates(request), many=True).data
