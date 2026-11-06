from django.utils.translation import gettext_lazy as _
from rest_framework import serializers

from content.models import Post, ScheduleItem
from content.photos import clean_photo


class PostSerializer(serializers.ModelSerializer):
    """Read by members. Whether a photo exists is all they get: its file stays behind a check."""

    has_photo = serializers.SerializerMethodField()

    class Meta:
        model = Post
        fields = [
            "id",
            "title_ar",
            "body_ar",
            "title_en",
            "body_en",
            "has_photo",
            "photo_description",
            "created_at",
            "updated_at",
        ]
        read_only_fields = fields

    def get_has_photo(self, post):
        return bool(post.photo)


class PostWriteSerializer(serializers.ModelSerializer):
    photo = serializers.FileField(required=False)
    remove_photo = serializers.BooleanField(required=False, default=False, write_only=True)
    photo_consent_confirmed = serializers.BooleanField(required=False, default=False)

    class Meta:
        model = Post
        fields = [
            "title_ar",
            "body_ar",
            "title_en",
            "body_en",
            "photo",
            "remove_photo",
            "photo_description",
            "photo_consent_confirmed",
        ]

    def validate_photo(self, upload):
        return clean_photo(upload)

    def validate(self, data):
        new_photo = data.get("photo")
        keeps_old = self.instance is not None and bool(self.instance.photo)
        if new_photo and not data.get("photo_consent_confirmed"):
            raise serializers.ValidationError(
                {"photo_consent_confirmed": _("Confirm this before publishing a photo.")}
            )
        if (new_photo or (keeps_old and not data.get("remove_photo"))) and not data.get(
            "photo_description", getattr(self.instance, "photo_description", "")
        ):
            raise serializers.ValidationError(
                {"photo_description": _("Describe the photo for people who can't see it.")}
            )
        return data


class ScheduleItemSerializer(serializers.ModelSerializer):
    class Meta:
        model = ScheduleItem
        fields = [
            "id",
            "kind",
            "title_ar",
            "title_en",
            "date",
            "start_time",
            "end_time",
            "place",
            "repeats_weekly",
            "last_date",
        ]

    def validate(self, data):
        def merged(name):
            return data.get(name, getattr(self.instance, name, None))

        end = merged("end_time")
        if end is not None and end <= merged("start_time"):
            raise serializers.ValidationError({"end_time": _("The end must be after the start.")})
        last = merged("last_date")
        if last is not None and last < merged("date"):
            raise serializers.ValidationError(
                {"last_date": _("The last date can't be before the first.")}
            )
        return data


class CancelSerializer(serializers.Serializer):
    date = serializers.DateField()
