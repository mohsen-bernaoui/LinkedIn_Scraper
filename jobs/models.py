from django.db import models


class Search(models.Model):
    name = models.CharField(max_length=80, unique=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["name"]

    def __str__(self):
        return self.name


class Import(models.Model):
    search = models.ForeignKey(Search, models.CASCADE, related_name="imports")
    file_name = models.CharField(max_length=200)
    digest = models.CharField(max_length=64)
    imported_at = models.DateTimeField()
    found = models.PositiveIntegerField()
    new = models.PositiveIntegerField()

    class Meta:
        ordering = ["-imported_at"]
        constraints = [models.UniqueConstraint(fields=["search", "digest"], name="same_file_once")]


class Posting(models.Model):
    class Status(models.TextChoices):
        NEW = "new", "New"
        SAVED = "saved", "Saved"
        APPLIED = "applied", "Applied"
        DISMISSED = "dismissed", "Not for me"

    search = models.ForeignKey(Search, models.CASCADE, related_name="postings")
    key = models.CharField(max_length=64)
    title = models.CharField(max_length=200)
    company = models.CharField(max_length=200, blank=True)
    location = models.CharField(max_length=200, blank=True)
    url = models.URLField(max_length=500, blank=True)
    posted_on = models.DateField(null=True)
    salary_low = models.DecimalField(max_digits=12, decimal_places=0, null=True)
    salary_high = models.DecimalField(max_digits=12, decimal_places=0, null=True)
    currency = models.CharField(max_length=3, blank=True)
    status = models.CharField(max_length=10, choices=Status, default=Status.NEW)
    first_seen = models.DateTimeField()
    last_seen = models.DateTimeField()

    class Meta:
        ordering = ["-first_seen", "title"]
        constraints = [models.UniqueConstraint(fields=["search", "key"], name="one_posting_per_search")]


class Sighting(models.Model):
    """A posting seen in an import. A TimescaleDB hypertable, partitioned by time."""

    pk = models.CompositePrimaryKey("posting_id", "seen_at")
    posting = models.ForeignKey(Posting, models.CASCADE, related_name="sightings")
    seen_at = models.DateTimeField()
    salary_mid = models.DecimalField(max_digits=12, decimal_places=0, null=True)
    currency = models.CharField(max_length=3, blank=True)
