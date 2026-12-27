import hashlib

from django.db import IntegrityError, transaction
from django.utils import timezone

from .models import Import, Posting, Sighting
from .parsers import parse


class ImportRefused(Exception):
    pass


@transaction.atomic
def import_page(search, file_name, content, now=None):
    now = now or timezone.now()
    jobs = parse(content.decode("utf-8", errors="replace"))
    if not jobs:
        raise ImportRefused("No job postings were found in that page.")
    try:
        with transaction.atomic():
            record = Import.objects.create(
                search=search, file_name=file_name[:200], digest=hashlib.sha256(content).hexdigest(),
                imported_at=now, found=len(jobs), new=0,
            )
    except IntegrityError:
        raise ImportRefused("That exact file was already imported for this search.") from None

    sightings = []
    for job in jobs:
        salary = job.salary
        posting, created = Posting.objects.get_or_create(
            search=search, key=job.key,
            defaults={"title": job.title, "first_seen": now, "last_seen": now},
        )
        record.new += created
        posting.title, posting.company, posting.location = job.title, job.company, job.location
        posting.url = job.url
        posting.posted_on = job.posted_on or posting.posted_on
        posting.last_seen = now
        # A later page may drop the salary; keep the one already published.
        if salary:
            posting.salary_low, posting.salary_high, posting.currency = salary.low, salary.high, salary.currency
        posting.save()
        sightings.append(Sighting(
            posting=posting, seen_at=now,
            salary_mid=(salary.low + salary.high) / 2 if salary else None,
            currency=salary.currency if salary else "",
        ))
    Sighting.objects.bulk_create(sightings)
    record.save(update_fields=["new"])
    return record
