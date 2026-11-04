import secrets

from django.conf import settings
from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand, CommandError

from churches.models import Church

FAKE_CHURCHES = ["FAKE Test Church One", "FAKE Test Church Two"]
FAKE_USERS = [
    ("fake.member@example.test", "member", False),
    ("fake.servant@example.test", "servant", False),
    ("fake.office@example.test", "office", True),
    ("fake.priest@example.test", "priest", True),
]


class Command(BaseCommand):
    help = "Create obviously fake churches and users for local development."

    def handle(self, *args, **options):
        if not settings.DEBUG:
            raise CommandError("seed_test_data only runs when DEBUG is on.")
        for name in FAKE_CHURCHES:
            _, created = Church.objects.get_or_create(name=name)
            self.stdout.write(f"{'Created' if created else 'Already exists'}: {name}")

        church = Church.objects.get(name=FAKE_CHURCHES[0])
        User = get_user_model()
        for email, role, is_publisher in FAKE_USERS:
            if User.objects.filter(email=email).exists():
                self.stdout.write(f"Already exists: {email}")
                continue
            password = secrets.token_urlsafe(18)
            User.objects.create_user(
                church,
                email=email,
                password=password,
                role=role,
                is_publisher=is_publisher,
                status=User.Status.ACTIVE,
            )
            self.stdout.write(f"Created: {email} with password {password}")
