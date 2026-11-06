from django.core.management.base import BaseCommand

from joining.services import expire_requests


class Command(BaseCommand):
    help = "Remove unconfirmed requests after 2 days and close others after 30. Run on a schedule."

    def handle(self, *args, **options):
        removed, expired, invitations = expire_requests()
        self.stdout.write(
            f"Removed {removed} unconfirmed, expired {expired} requests, "
            f"removed {invitations} old invitations."
        )
