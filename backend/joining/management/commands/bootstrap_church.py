from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction

from accounts.models import normalize_identifier
from churches.models import Church
from joining import services

User = get_user_model()


class Command(BaseCommand):
    help = "Create a church and invite its first office user, who can then invite others."

    def add_arguments(self, parser):
        parser.add_argument("church", help="The church's name.")
        parser.add_argument("email", help="The first office user's email.")

    def handle(self, *args, **options):
        email = normalize_identifier(options["email"])
        if not email:
            raise CommandError("Give an email address.")
        if Church.objects.filter(name=options["church"]).exists():
            raise CommandError("A church with that name already exists.")
        if User.objects.filter(email=email).exists():
            raise CommandError("That email already has an account.")

        with transaction.atomic():
            church = Church.objects.create(name=options["church"])
            services.settings_for(church)
            _, sent = services.create_invitation(church, None, email, role=User.Role.OFFICE)
        self.stdout.write(f"Created {church.name}. Invitation email sent: {sent}.")
        self.stdout.write("Load the consent wording with set_consent_wording before it's used.")
