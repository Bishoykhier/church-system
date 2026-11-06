import secrets

from django.conf import settings
from django.db import models
from django.db.models import Q
from django.utils import timezone
from django.utils.translation import gettext_lazy as _

from churches.models import Church, ChurchOwnedModel
from core.models import BaseModel


def new_link_token():
    return secrets.token_urlsafe(32)


class JoinSettings(BaseModel):
    church = models.OneToOneField(Church, on_delete=models.PROTECT, related_name="join_settings")
    # Stored as it is, because staff need to read it. It only opens the request form.
    link_token = models.CharField(max_length=64, unique=True, default=new_link_token)
    registrations_paused = models.BooleanField(default=False)


class ConsentWording(ChurchOwnedModel):
    version = models.PositiveIntegerField()
    text_ar = models.TextField()
    text_en = models.TextField()
    is_current = models.BooleanField(default=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["church", "version"], name="one_wording_per_version"),
            models.UniqueConstraint(
                fields=["church"], condition=Q(is_current=True), name="one_current_wording"
            ),
        ]


class ApplicantDetails(ChurchOwnedModel):
    """Details held only until a request is decided, then removed."""

    name_ar = models.CharField(max_length=200, blank=True)
    name_en = models.CharField(max_length=200, blank=True)
    date_of_birth = models.DateField(null=True, blank=True)
    gender = models.CharField(max_length=6, blank=True)
    phone = models.CharField(max_length=30, blank=True)
    email = models.EmailField(null=True, blank=True)
    address = models.TextField(max_length=500, blank=True)

    class Meta:
        abstract = True


class JoinRequest(ApplicantDetails):
    class Status(models.TextChoices):
        AWAITING_EMAIL = "awaiting_email", _("Awaiting email confirmation")
        AWAITING_VOUCH = "awaiting_vouch", _("Awaiting vouching")
        VOUCHED = "vouched", _("Vouched")
        APPROVED = "approved", _("Approved")
        DECLINED = "declined", _("Declined")
        CANCELLED = "cancelled", _("Cancelled")
        EXPIRED = "expired", _("Expired")

    status = models.CharField(max_length=14, choices=Status.choices)
    assisted = models.BooleanField(default=False)
    # Assisted requests have no private link, so this is empty for them.
    token_hash = models.CharField(max_length=64, unique=True, null=True, blank=True)
    voucher = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="requests_to_vouch"
    )
    vouched_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.PROTECT, related_name="+"
    )
    vouched_at = models.DateTimeField(null=True, blank=True)
    decided_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.PROTECT, related_name="+"
    )
    decided_at = models.DateTimeField(null=True, blank=True)
    expires_at = models.DateTimeField()
    person = models.ForeignKey(
        "register.Person", null=True, blank=True, on_delete=models.PROTECT, related_name="+"
    )


class Invitation(ChurchOwnedModel):
    email = models.EmailField()
    name_ar = models.CharField(max_length=200, blank=True)
    name_en = models.CharField(max_length=200, blank=True)
    # The role is set by whoever invites, and the invited person can't change it.
    role = models.CharField(max_length=10, default="member")
    invited_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.PROTECT, related_name="+"
    )
    token_hash = models.CharField(max_length=64, unique=True)
    expires_at = models.DateTimeField()
    accepted_at = models.DateTimeField(null=True, blank=True)


class ConsentRecord(ChurchOwnedModel):
    """Evidence of consent. The links fill in as the request, person and login come to exist."""

    class Source(models.TextChoices):
        ONLINE = "online", _("Online")
        PAPER = "paper", _("Signed paper form")

    wording = models.ForeignKey(ConsentWording, on_delete=models.PROTECT, related_name="+")
    accepted_at = models.DateTimeField(default=timezone.now)
    source = models.CharField(max_length=6, choices=Source.choices)
    recorded_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.PROTECT, related_name="+"
    )
    join_request = models.ForeignKey(
        JoinRequest, null=True, blank=True, on_delete=models.CASCADE, related_name="consents"
    )
    person = models.ForeignKey(
        "register.Person", null=True, blank=True, on_delete=models.PROTECT, related_name="consents"
    )
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        blank=True,
        on_delete=models.PROTECT,
        related_name="consents",
    )
