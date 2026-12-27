from datetime import timedelta

from django.conf import settings
from django.core.management.base import BaseCommand
from django.utils import timezone

from jobs.importer import import_page
from jobs.models import Search

NAME = "Java developer, Tunisia (sample data)"


class Command(BaseCommand):
    help = "Load four weeks of invented sample pages, once."

    def handle(self, **options):
        search, created = Search.objects.get_or_create(name=NAME)
        if not created:
            return
        pages = sorted((settings.BASE_DIR / "sample").glob("*.html"))
        for weeks_ago, page in zip(range(len(pages) - 1, -1, -1), pages):
            import_page(search, page.name, page.read_bytes(), now=timezone.now() - timedelta(weeks=weeks_ago))
