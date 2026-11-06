from django.core.validators import RegexValidator
from django.utils import timezone
from django.utils.translation import gettext_lazy as _
from rest_framework import serializers

from accounts.models import normalize_identifier
from register.models import ChangeRequest, Family, Person, SacramentRecord

ADULT_AGE = 18
PHONE_VALIDATOR = RegexValidator(r"^\+?[\d\s-]{6,30}$", _("Enter a valid phone number."))


def validate_adult(value):
    today = timezone.localdate()
    if value > today:
        raise serializers.ValidationError(_("The date can't be in the future."))
    had_birthday = (today.month, today.day) >= (value.month, value.day)
    if today.year - value.year - (0 if had_birthday else 1) < ADULT_AGE:
        raise serializers.ValidationError(_("The register only holds adults for now."))
    return value


def _validate_sacrament_date(value):
    if value > timezone.localdate():
        raise serializers.ValidationError(_("The date can't be in the future."))
    return value


def _validate_marriage_fields(kind, spouse_name, spouse=None):
    if kind != SacramentRecord.Kind.MARRIAGE and (spouse or spouse_name):
        raise serializers.ValidationError(_("Only a marriage record can name a spouse."))
    if spouse and spouse_name:
        raise serializers.ValidationError(_("Give a spouse from the register or a name, not both."))


class MyRecordSerializer(serializers.ModelSerializer):
    """A person's view of their own record. Only phone and address can be edited."""

    class Meta:
        model = Person
        fields = [
            "id",
            "name_ar",
            "name_en",
            "date_of_birth",
            "gender",
            "phone",
            "email",
            "address",
            "family",
            "status",
        ]
        read_only_fields = [f for f in fields if f not in ("phone", "address")]
        extra_kwargs = {"phone": {"validators": [PHONE_VALIDATOR]}}


class FamilyMemberSerializer(serializers.ModelSerializer):
    """What adult family members see of each other: names and contact details only."""

    class Meta:
        model = Person
        fields = ["id", "name_ar", "name_en", "phone", "email", "address"]
        read_only_fields = fields


class MySacramentSerializer(serializers.ModelSerializer):
    spouse_name = serializers.CharField(source="spouse_display_name", read_only=True)

    class Meta:
        model = SacramentRecord
        fields = ["id", "person", "kind", "date", "place", "spouse_name"]
        read_only_fields = fields


class PersonListSerializer(serializers.ModelSerializer):
    """Minimal fields, so a search result doesn't expose more than it must."""

    class Meta:
        model = Person
        fields = ["id", "name_ar", "name_en", "status", "family"]
        read_only_fields = fields


class _ChurchScopedSerializer(serializers.ModelSerializer):
    """Limits record pickers to the signed-in person's church."""

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        church_id = self.context["request"].user.church_id
        for name, queryset in self.scoped_fields().items():
            self.fields[name].queryset = queryset.filter(church_id=church_id)

    def scoped_fields(self):
        return {}


class PersonDetailSerializer(_ChurchScopedSerializer):
    has_account = serializers.SerializerMethodField()

    class Meta:
        model = Person
        fields = [
            "id",
            "name_ar",
            "name_en",
            "date_of_birth",
            "gender",
            "phone",
            "email",
            "address",
            "family",
            "status",
            "has_account",
        ]
        read_only_fields = ["status"]
        extra_kwargs = {
            "date_of_birth": {"required": True, "allow_null": False},
            "phone": {"validators": [PHONE_VALIDATOR]},
        }

    def scoped_fields(self):
        return {"family": Family.objects.all()}

    def get_has_account(self, person):
        return person.user_id is not None

    def validate_date_of_birth(self, value):
        return validate_adult(value)

    def validate_email(self, value):
        value = normalize_identifier(value)
        if self.instance and self.instance.user_id and value != self.instance.email:
            raise serializers.ValidationError(
                _("This person has a login, so only they can change this email.")
            )
        return value

    def validate(self, data):
        name_ar = data.get("name_ar", getattr(self.instance, "name_ar", ""))
        name_en = data.get("name_en", getattr(self.instance, "name_en", ""))
        if not name_ar and not name_en:
            raise serializers.ValidationError(_("Give a name in Arabic or English."))
        return data


class FamilySerializer(serializers.ModelSerializer):
    class Meta:
        model = Family
        fields = ["id", "name"]


class FamilyDetailSerializer(serializers.ModelSerializer):
    members = PersonListSerializer(many=True, read_only=True)

    class Meta:
        model = Family
        fields = ["id", "name", "members"]


class SacramentSerializer(_ChurchScopedSerializer):
    person_name = serializers.CharField(source="person.__str__", read_only=True)
    spouse_display_name = serializers.CharField(read_only=True)

    class Meta:
        model = SacramentRecord
        fields = [
            "id",
            "person",
            "person_name",
            "kind",
            "date",
            "place",
            "spouse",
            "spouse_name",
            "spouse_display_name",
        ]

    def scoped_fields(self):
        return {"person": Person.objects.all(), "spouse": Person.objects.all()}

    def validate_date(self, value):
        return _validate_sacrament_date(value)

    def validate(self, data):
        def merged(name):
            return data.get(name, getattr(self.instance, name, None))

        _validate_marriage_fields(merged("kind"), merged("spouse_name"), merged("spouse"))
        if merged("spouse") and merged("spouse") == merged("person"):
            raise serializers.ValidationError(_("A person can't be their own spouse."))
        return data


class ProposedValuesSerializer(serializers.Serializer):
    """The values a member may propose. Linking a spouse's record is left to staff."""

    kind = serializers.ChoiceField(choices=SacramentRecord.Kind.choices)
    date = serializers.DateField()
    place = serializers.CharField(max_length=200)
    spouse_name = serializers.CharField(max_length=200, required=False, allow_blank=True)

    def validate_date(self, value):
        return _validate_sacrament_date(value)

    def validate(self, data):
        _validate_marriage_fields(data["kind"], data.get("spouse_name", ""))
        return data


class ChangeRequestCreateSerializer(ProposedValuesSerializer):
    sacrament = serializers.PrimaryKeyRelatedField(
        queryset=SacramentRecord.objects.none(), required=False, allow_null=True
    )

    def __init__(self, *args, own_records=None, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["sacrament"].queryset = own_records

    def validate(self, data):
        data = super().validate(data)
        record = data.get("sacrament")
        if record is not None and record.kind != data["kind"]:
            raise serializers.ValidationError(_("A record's kind can't be changed by request."))
        return data


class ChangeRequestSerializer(serializers.ModelSerializer):
    person_name = serializers.CharField(source="person.__str__", read_only=True)
    current = serializers.SerializerMethodField()

    class Meta:
        model = ChangeRequest
        fields = [
            "id",
            "person",
            "person_name",
            "sacrament",
            "current",
            "proposed",
            "status",
            "created_at",
            "reviewed_at",
        ]
        read_only_fields = fields

    def get_current(self, change):
        """The record's values today, so a reviewer can compare them with the proposal."""
        record = change.sacrament
        if record is None:
            return None
        return {
            "kind": record.kind,
            "date": record.date,
            "place": record.place,
            "spouse_name": record.spouse_display_name,
        }
