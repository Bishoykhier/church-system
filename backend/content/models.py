from django.conf import settings
from django.db import models
from django.db.models import F, Q
from django.utils.translation import gettext_lazy as _

from churches.models import ChurchOwnedModel
from content.storage import PrivateStorage


class Post(ChurchOwnedModel):
    title_ar = models.CharField(max_length=200)
    body_ar = models.TextField(max_length=5000)
    title_en = models.CharField(max_length=200, blank=True)
    body_en = models.TextField(max_length=5000, blank=True)
    photo = models.ImageField(storage=PrivateStorage(), blank=True)
    photo_description = models.CharField(max_length=300, blank=True)
    # The publisher's promise that everyone identifiable agreed, and that no children are shown.
    photo_consent_confirmed = models.BooleanField(default=False)
    published_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="+"
    )
    withdrawn_at = models.DateTimeField(null=True, blank=True)
    withdrawn_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.PROTECT, related_name="+"
    )

    class Meta:
        ordering = ["-created_at"]


class ScheduleItem(ChurchOwnedModel):
    """Times are Cairo wall-clock times, so a weekly service keeps its hour when clocks change."""

    class Kind(models.TextChoices):
        LITURGY = "liturgy", _("Divine Liturgy")
        CLASS = "class", _("Class")
        EVENT = "event", _("Event")

    kind = models.CharField(max_length=7, choices=Kind.choices)
    title_ar = models.CharField(max_length=200)
    title_en = models.CharField(max_length=200, blank=True)
    date = models.DateField()
    start_time = models.TimeField()
    end_time = models.TimeField(null=True, blank=True)
    place = models.CharField(max_length=200, blank=True)
    repeats_weekly = models.BooleanField(default=False)
    last_date = models.DateField(null=True, blank=True)

    class Meta:
        constraints = [
            models.CheckConstraint(
                condition=Q(end_time__isnull=True) | Q(end_time__gt=F("start_time")),
                name="schedule_ends_after_it_starts",
            ),
        ]


class ScheduleCancellation(models.Model):
    item = models.ForeignKey(ScheduleItem, on_delete=models.CASCADE, related_name="cancellations")
    date = models.DateField()

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["item", "date"], name="one_cancellation_per_date"),
        ]
