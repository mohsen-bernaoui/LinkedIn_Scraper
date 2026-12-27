from pathlib import Path

from django.core.management.base import BaseCommand, CommandError

from jobs.importer import ImportRefused, import_page
from jobs.models import Search


class Command(BaseCommand):
    help = "Import every .html file in a folder into a search."

    def add_arguments(self, parser):
        parser.add_argument("search")
        parser.add_argument("folder")

    def handle(self, search, folder, **options):
        pages = sorted(Path(folder).glob("*.htm*"))
        if not pages:
            raise CommandError(f"No .html files in {folder}")
        record_search, _ = Search.objects.get_or_create(name=search)
        for page in pages:
            try:
                record = import_page(record_search, page.name, page.read_bytes())
                self.stdout.write(f"{page.name}: {record.found} postings, {record.new} new")
            except ImportRefused as refused:
                self.stdout.write(f"{page.name}: {refused}")
