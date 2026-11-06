from pathlib import Path

from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from django.db.models import Max

from audit import services as audit
from churches.models import Church
from joining.models import ConsentWording


class Command(BaseCommand):
    help = "Load the lawyer-approved consent wording as a church's new current version."

    def add_arguments(self, parser):
        parser.add_argument("church", help="The church's exact name.")
        parser.add_argument("arabic_file")
        parser.add_argument("english_file")

    def handle(self, *args, **options):
        church = Church.objects.filter(name=options["church"]).first()
        if church is None:
            raise CommandError("No church has that name.")
        text_ar = self._read(options["arabic_file"])
        text_en = self._read(options["english_file"])

        with transaction.atomic():
            wordings = ConsentWording.objects.for_church(church)
            latest = wordings.aggregate(latest=Max("version"))["latest"] or 0
            wordings.filter(is_current=True).update(is_current=False)
            wording = ConsentWording.objects.create(
                church=church, version=latest + 1, text_ar=text_ar, text_en=text_en
            )
            audit.record(None, "consent.wording_set", wording, church=church)
        self.stdout.write(f"Consent wording version {wording.version} is now current.")

    def _read(self, path):
        try:
            text = Path(path).read_text(encoding="utf-8").strip()
        except OSError as error:
            raise CommandError(f"Could not read {path}.") from error
        if not text:
            raise CommandError(f"{path} is empty.")
        return text
