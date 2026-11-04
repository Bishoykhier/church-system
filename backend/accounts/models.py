from django.conf import settings
from django.contrib.auth.base_user import AbstractBaseUser, BaseUserManager
from django.contrib.auth.models import PermissionsMixin
from django.contrib.auth.validators import UnicodeUsernameValidator
from django.db import models
from django.db.models import Q
from django.utils.translation import gettext_lazy as _

from churches.models import ChurchOwnedModel, ChurchOwnedQuerySet
from core.models import BaseModel


def normalize_identifier(value):
    """Lowercase a login identifier, and store a blank one as empty (NULL)."""
    return value.strip().lower() or None if value else None


class UserManager(BaseUserManager.from_queryset(ChurchOwnedQuerySet)):
    def get_by_natural_key(self, email):
        return self.get(email=normalize_identifier(email))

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

    class Role(models.TextChoices):
        MEMBER = "member", _("Member")
        SERVANT = "servant", _("Servant")
        OFFICE = "office", _("Office staff")
        PRIEST = "priest", _("Priest")

    email = models.EmailField(unique=True, null=True, blank=True)
    username = models.CharField(
        max_length=150,
        unique=True,
        null=True,
        blank=True,
        validators=[UnicodeUsernameValidator()],
    )
    status = models.CharField(max_length=10, choices=Status.choices, default=Status.PENDING)
    role = models.CharField(max_length=10, choices=Role.choices, default=Role.MEMBER)
    is_publisher = models.BooleanField(default=False)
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

    @property
    def requires_email_code(self):
        return self.role != self.Role.MEMBER or self.is_staff or self.is_superuser

    def close(self):
        """Close the account. Its sessions stop working because it is no longer active."""
        self.status = self.Status.CLOSED
        self.save(update_fields=["status", "updated_at"])
        self.auth_token_set.all().delete()
        self.login_challenges.all().delete()

    def remove_login_details(self):
        """Close the account and remove its email, for someone who has left the church."""
        self.close()
        self.email = None
        self.username = f"closed-{self.pk}"
        self.set_unusable_password()
        self.save(update_fields=["email", "username", "password", "updated_at"])

    def save(self, *args, **kwargs):
        self.email = normalize_identifier(self.email)
        self.username = normalize_identifier(self.username)
        super().save(*args, **kwargs)

    def __str__(self):
        return self.email or self.username


class LoginChallenge(BaseModel):
    """A pending email code. Only a keyed hash of the code is ever stored."""

    class Client(models.TextChoices):
        WEB = "web", "Website"
        MOBILE = "mobile", "Mobile app"

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="login_challenges"
    )
    code_hash = models.CharField(max_length=128)
    client = models.CharField(max_length=6, choices=Client.choices)
    expires_at = models.DateTimeField()
    attempts = models.PositiveSmallIntegerField(default=0)
