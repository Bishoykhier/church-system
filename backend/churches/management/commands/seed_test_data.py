from django.conf import settings
from django.core.management.base import BaseCommand, CommandError

from churches.models import Church

FAKE_CHURCHES = ["FAKE Test Church One", "FAKE Test Church Two"]


class Command(BaseCommand):
    help = "Create obviously fake churches for local development."

    def handle(self, *args, **options):
        if not settings.DEBUG:
            raise CommandError("seed_test_data only runs when DEBUG is on.")
        for name in FAKE_CHURCHES:
            _, created = Church.objects.get_or_create(name=name)
            self.stdout.write(f"{'Created' if created else 'Already exists'}: {name}")
