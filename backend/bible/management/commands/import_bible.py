from pathlib import Path

from django.core.management.base import BaseCommand, CommandError

from bible.importer import BibleImportError, load, read_directory

DATA = Path(__file__).resolve().parents[2] / "data"


class Command(BaseCommand):
    help = "Load a translation from bible/data, or from another folder with a manifest."

    def add_arguments(self, parser):
        parser.add_argument("translation", help="A folder name in bible/data, or a full path.")

    def handle(self, *args, **options):
        folder = Path(options["translation"])
        if not folder.is_absolute():
            folder = DATA / folder
        try:
            manifest, books = read_directory(folder)
            translation = load(manifest, books)
        except BibleImportError as error:
            raise CommandError(str(error)) from error
        self.stdout.write(
            f"Loaded {translation.code}: {len(books)} books. "
            "Members won't see it until approve_bible is run."
        )
