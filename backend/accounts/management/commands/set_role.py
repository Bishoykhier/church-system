from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction

from accounts.models import normalize_identifier
from accounts.services import security_log
from audit import services as audit

User = get_user_model()


class Command(BaseCommand):
    help = "Set a user's role. There is deliberately no API for this yet."

    def add_arguments(self, parser):
        parser.add_argument("email")
        parser.add_argument("role", choices=User.Role.values)
        parser.add_argument(
            "--publisher",
            action="store_true",
            help="Name this person as a publisher (office staff and priests only).",
        )

    def handle(self, *args, **options):
        user = User.objects.filter(email=normalize_identifier(options["email"])).first()
        if user is None:
            raise CommandError("No user has that email.")
        if not user.email:
            raise CommandError("This user has no email, so they could not get sign-in codes.")
        if options["publisher"] and options["role"] not in (User.Role.OFFICE, User.Role.PRIEST):
            raise CommandError("Only office staff and priests can be publishers.")

        user.role = options["role"]
        user.is_publisher = options["publisher"]
        with transaction.atomic():
            user.save(update_fields=["role", "is_publisher", "updated_at"])
            audit.record(None, "role.changed", user, fields=["role", "is_publisher"])
        security_log.info(
            "role.changed user=%s role=%s publisher=%s", user.pk, user.role, user.is_publisher
        )
        self.stdout.write(f"Updated {user}: role={user.role}, publisher={user.is_publisher}")
