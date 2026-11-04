from django.contrib.auth.base_user import AbstractBaseUser, BaseUserManager
from django.contrib.auth.models import PermissionsMixin
from django.contrib.auth.validators import UnicodeUsernameValidator
from django.db import models
from django.db.models import Q
from django.utils.translation import gettext_lazy as _

from churches.models import ChurchOwnedModel, ChurchOwnedQuerySet


def _normalize(value):
    """Lowercase a login identifier, and store a blank one as empty (NULL)."""
    return value.strip().lower() or None if value else None


class UserManager(BaseUserManager.from_queryset(ChurchOwnedQuerySet)):
    def get_by_natural_key(self, email):
        return self.get(email=_normalize(email))

    def create_user(self, church, email=None, username=None, password=None, **extra_fields):
        user = self.model(church=church, email=email, username=username, **extra_fields)
        user.set_password(password)
        user.save(using=self._db)
        return user

    def create_superuser(self, church, email, password, **extra_fields):
        extra_fields.update(status=User.Status.ACTIVE, is_staff=True, is_superuser=True)
        return self.create_user(church, email=email, password=password, **extra_fields)


class User(AbstractBaseUser, PermissionsMixin, ChurchOwnedModel):
    """A login. Children without email use a guardian-issued username in stage 2."""

    class Status(models.TextChoices):
        PENDING = "pending", _("Pending")
        ACTIVE = "active", _("Active")
        SUSPENDED = "suspended", _("Suspended")
        CLOSED = "closed", _("Closed")

    email = models.EmailField(unique=True, null=True, blank=True)
    username = models.CharField(
        max_length=150,
        unique=True,
        null=True,
        blank=True,
        validators=[UnicodeUsernameValidator()],
    )
    status = models.CharField(max_length=10, choices=Status.choices, default=Status.PENDING)
    is_staff = models.BooleanField(default=False)

    objects = UserManager()

    USERNAME_FIELD = "email"
    REQUIRED_FIELDS = ["church"]

    class Meta:
        constraints = [
            models.CheckConstraint(
                condition=Q(email__isnull=False) | Q(username__isnull=False),
                name="user_has_email_or_username",
            ),
        ]

    @property
    def is_active(self):
        return self.status == self.Status.ACTIVE

    def save(self, *args, **kwargs):
        self.email = _normalize(self.email)
        self.username = _normalize(self.username)
        super().save(*args, **kwargs)

    def __str__(self):
        return self.email or self.username
