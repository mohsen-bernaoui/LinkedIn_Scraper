"""Numbers for one search, worked out by the database."""
from django.db import connection


def _rows(sql, params):
    with connection.cursor() as cursor:
        cursor.execute(sql, params)
        names = [column.name for column in cursor.description]
        return [dict(zip(names, row)) for row in cursor.fetchall()]


# Every statistic is for one currency: amounts in different currencies are never mixed.
MID = "(salary_low + salary_high) / 2"
WHERE = "search_id = %s AND salary_low IS NOT NULL AND currency = %s"


def currencies(search):
    return [r["currency"] for r in _rows(
        "SELECT currency FROM jobs_posting WHERE search_id = %s AND currency <> ''"
        " GROUP BY currency ORDER BY count(*) DESC, currency", [search.pk])]


def summary(search, currency):
    return _rows(
        f"""SELECT count(*) AS with_salary,
                   percentile_cont(0.25) WITHIN GROUP (ORDER BY {MID}) AS p25,
                   percentile_cont(0.5) WITHIN GROUP (ORDER BY {MID}) AS median,
                   percentile_cont(0.75) WITHIN GROUP (ORDER BY {MID}) AS p75
            FROM jobs_posting WHERE {WHERE}""", [search.pk, currency])[0]


def by_column(search, currency, column, limit=8):
    assert column in ("company", "location")  # never from user input
    return _rows(
        f"""SELECT {column} AS label, count(*) AS postings,
                   percentile_cont(0.5) WITHIN GROUP (ORDER BY {MID}) AS median
            FROM jobs_posting WHERE {WHERE} AND {column} <> ''
            GROUP BY {column} ORDER BY median DESC, postings DESC LIMIT %s""",
        [search.pk, currency, limit])


def weekly(search, currency, weeks=12):
    rows = _rows(
        """SELECT time_bucket('7 days', s.seen_at) AS week,
                  count(DISTINCT s.posting_id) AS postings,
                  percentile_cont(0.5) WITHIN GROUP (ORDER BY s.salary_mid)
                      FILTER (WHERE s.currency = %s) AS median
           FROM jobs_sighting s JOIN jobs_posting p ON p.id = s.posting_id
           WHERE p.search_id = %s GROUP BY week ORDER BY week DESC LIMIT %s""",
        [currency, search.pk, weeks])
    return rows[::-1]


def offer_percentile(search, currency, offer):
    """Share of published salaries at or below the offer, 0 to 100."""
    row = _rows(
        f"""SELECT count(*) AS total, count(*) FILTER (WHERE {MID} <= %s) AS below
            FROM jobs_posting WHERE {WHERE}""", [offer, search.pk, currency])[0]
    return round(100 * row["below"] / row["total"]) if row["total"] else None
