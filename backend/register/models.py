from django.conf import settings
from django.db import models
from django.db.models import Q
from django.utils.translation import gettext_lazy as _

from churches.models import ChurchOwnedModel
from register.search import normalize_search


class Family(ChurchOwnedModel):
    name = models.CharField(max_length=200, blank=True)


class Person(ChurchOwnedModel):
    """Someone in the register. They can exist here before they have a login."""

    class Status(models.TextChoices):
        ACTIVE = "active", _("Active")
        LEFT = "left", _("Left")
        DECEASED = "deceased", _("Deceased")

    class Gender(models.TextChoices):
        MALE = "male", _("Male")
        FEMALE = "female", _("Female")

    name_ar = models.CharField(max_length=200, blank=True)
    name_en = models.CharField(max_length=200, blank=True)
    date_of_birth = models.DateField(null=True, blank=True)
    gender = models.CharField(max_length=6, choices=Gender.choices, blank=True)
    phone = models.CharField(max_length=30, blank=True)
    email = models.EmailField(null=True, blank=True)
    address = models.TextField(max_length=500, blank=True)
    family = models.ForeignKey(
        Family, null=True, blank=True, on_delete=models.SET_NULL, related_name="members"
    )
    status = models.CharField(max_length=8, choices=Status.choices, default=Status.ACTIVE)
    user = models.OneToOneField(
        settings.AUTH_USER_MODEL,
        null=True,
        blank=True,
        on_delete=models.PROTECT,
        related_name="person",
    )
    search_text = models.TextField(blank=True, editable=False, db_index=False)

    class Meta:
        constraints = [
            models.CheckConstraint(
                condition=~Q(name_ar="") | ~Q(name_en=""),
                name="person_has_a_name",
            ),
        ]

    def save(self, *args, **kwargs):
        self.search_text = normalize_search(f"{self.name_ar} {self.name_en}")
        update_fields = kwargs.get("update_fields")
        if update_fields is not None:
            kwargs["update_fields"] = {*update_fields, "search_text"}
        super().save(*args, **kwargs)

    def __str__(self):
        return self.name_ar or self.name_en


class SacramentRecord(ChurchOwnedModel):
    class Kind(models.TextChoices):
        BAPTISM = "baptism", _("Baptism")
        CHRISMATION = "chrismation", _("Chrismation")
        MARRIAGE = "marriage", _("Marriage")

    person = models.ForeignKey(Person, on_delete=models.PROTECT, related_name="sacraments")
    kind = models.CharField(max_length=11, choices=Kind.choices)
    date = models.DateField()
    place = models.CharField(max_length=200)
    # For a marriage: the spouse if they are in the register, otherwise only their name.
    spouse = models.ForeignKey(
        Person, null=True, blank=True, on_delete=models.PROTECT, related_name="marriages_as_spouse"
    )
    spouse_name = models.CharField(max_length=200, blank=True)

    @property
    def spouse_display_name(self):
        return str(self.spouse) if self.spouse_id else self.spouse_name


class ChangeRequest(ChurchOwnedModel):
    """A member's proposed change to a church record. Nothing changes until it is approved."""

    class Status(models.TextChoices):
        PENDING = "pending", _("Pending")
        APPROVED = "approved", _("Approved")
        DECLINED = "declined", _("Declined")
        CANCELLED = "cancelled", _("Cancelled")

    person = models.ForeignKey(Person, on_delete=models.PROTECT, related_name="change_requests")
    sacrament = models.ForeignKey(
        SacramentRecord,
        null=True,
        blank=True,
        on_delete=models.PROTECT,
        related_name="change_requests",
    )
    proposed = models.JSONField()
    # When the record last changed at request time, so an old request can't overwrite newer work.
    sacrament_updated_at = models.DateTimeField(null=True, blank=True)
    status = models.CharField(max_length=9, choices=Status.choices, default=Status.PENDING)
    requested_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="+"
    )
    reviewed_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.PROTECT, related_name="+"
    )
    reviewed_at = models.DateTimeField(null=True, blank=True)
