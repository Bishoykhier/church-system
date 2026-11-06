from django.core.management.base import BaseCommand, CommandError
from django.db import transaction

from audit import services as audit
from bible.models import Book, ChurchBibleApproval, Translation
from churches.models import Church


class Command(BaseCommand):
    help = "Record a priest's approval of a translation for a church, so its members can read it."

    def add_arguments(self, parser):
        parser.add_argument("church", help="The church's exact name.")
        parser.add_argument("translation", help="The translation's code, such as arb-vd.")
        parser.add_argument("--approved-by", required=True, help="The approving priest's name.")
        parser.add_argument(
            "--exclude",
            default="",
            help="Book codes the priest leaves out, separated by commas, such as 1ES,2ES.",
        )

    def handle(self, *args, **options):
        church = Church.objects.filter(name=options["church"]).first()
        if church is None:
            raise CommandError("No church has that name.")
        translation = Translation.objects.filter(code=options["translation"]).first()
        if translation is None:
            raise CommandError("That translation isn't loaded.")
        excluded = sorted(code.strip() for code in options["exclude"].split(",") if code.strip())
        known = set(Book.objects.filter(translation=translation).values_list("code", flat=True))
        unknown = set(excluded) - known
        if unknown:
            raise CommandError(f"This translation doesn't have: {sorted(unknown)}")

        with transaction.atomic():
            approval, _ = ChurchBibleApproval.objects.update_or_create(
                church=church,
                translation=translation,
                defaults={"approved_by": options["approved_by"], "excluded_books": excluded},
            )
            audit.record(
                None,
                "bible.approved",
                approval,
                detail={"translation": translation.code, "excluded": excluded},
                church=church,
            )
        self.stdout.write(f"{translation.code} is approved for {church.name}.")
