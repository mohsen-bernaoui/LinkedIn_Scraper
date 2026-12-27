"""Turns a saved results page into job postings. No database here.

Two formats are understood:
* LinkedIn's public search results (one card per job),
* schema.org JobPosting data, which many job boards and career pages embed.
"""
import hashlib
import json
import re
from dataclasses import dataclass
from datetime import date
from decimal import Decimal, InvalidOperation

from bs4 import BeautifulSoup

PER_YEAR = {"year": 1, "month": 12, "week": 52, "day": 260, "hour": 2080}
CURRENCIES = {"$": "USD", "€": "EUR", "£": "GBP"}
AMOUNT = re.compile(r"([$€£])\s?(\d[\d,.]*)\s?([kK])?")
PERIOD = re.compile(r"(?:/|\bper\s+|\ban?\s+)(year|yr|month|mo|week|wk|day|hour|hr)\b", re.I)
SHORT = {"yr": "year", "mo": "month", "wk": "week", "hr": "hour"}


@dataclass(frozen=True)
class Salary:
    low: Decimal  # per year
    high: Decimal
    currency: str


@dataclass(frozen=True)
class Job:
    key: str
    title: str
    company: str
    location: str
    url: str
    posted_on: date | None
    salary: Salary | None


CONTROL = re.compile(r"[\x00-\x08\x0e-\x1f\x7f]")


def _number(text, thousands=False):
    try:
        value = Decimal(text.replace(",", ""))
    except InvalidOperation:
        return None
    # NaN, infinity and absurd magnitudes would make the arithmetic that follows raise.
    if not value.is_finite() or value.adjusted() > 9:
        return None
    return value * 1000 if thousands else value


def _yearly(low, high, period, currency):
    factor = PER_YEAR.get(period)
    if factor is None or low is None:
        return None
    high = high if high is not None else low
    if not (len(currency[:3]) == 3 and currency[:3].isalpha()):
        return None
    low, high = sorted((low * factor, high * factor))
    # Outside this range it is a typo or a different unit, and would distort the statistics.
    if not 1000 <= low <= high <= 100_000_000:
        return None
    return Salary(low.quantize(Decimal("1")), high.quantize(Decimal("1")), currency[:3].upper())


def parse_salary(text):
    """'$90,000.00/yr - $120,000.00/yr', '$45/hr' or '€50K a year' as a yearly range."""
    amounts = AMOUNT.findall(text or "")
    if not amounts:
        return None
    values = [_number(number, bool(k)) for _, number, k in amounts[:2]]
    period = PERIOD.search(text)
    if period:
        unit = period.group(1).lower()
        unit = SHORT.get(unit, unit)
    else:
        unit = "year" if values[0] and values[0] >= 1000 else None
    return _yearly(values[0], values[1] if len(values) > 1 else None, unit, CURRENCIES[amounts[0][0]])


def _web_url(url):
    url = (url or "").strip()
    # Only web links: a saved page must not be able to plant a "javascript:" link.
    return url.split("?")[0][:500] if url.lower().startswith(("https://", "http://")) else ""


def _date(text):
    try:
        return date.fromisoformat((text or "")[:10])
    except ValueError:
        return None


def _clean(value):
    """One line of text, without what PostgreSQL or Excel would refuse."""
    text = str(value or "").encode("utf-8", "ignore").decode()
    return " ".join(CONTROL.sub("", text).split())


def _job(title, company, location, url, posted_on, salary):
    title, company, location = (_clean(v)[:200] for v in (title, company, location))
    if not title:
        return None
    url = _web_url(_clean(url))
    identity = url or f"{title}|{company}|{location}".lower()
    return Job(hashlib.sha256(identity.encode()).hexdigest(), title, company, location, url, posted_on, salary)


def _linkedin(soup):
    for title in soup.select(".base-search-card__title"):
        card = title.find_parent(class_="base-card") or title.find_parent("li") or title.parent.parent

        def text(selector, card=card):
            found = card.select_one(selector)
            return found.get_text(" ", strip=True) if found else ""

        link = card.select_one("a.base-card__full-link")
        when = card.select_one("time[datetime]")
        yield _job(
            title.get_text(" ", strip=True),
            text(".base-search-card__subtitle"),
            text(".job-search-card__location"),
            (link or card).get("href", ""),
            _date(when["datetime"]) if when else None,
            parse_salary(text(".job-search-card__salary-info")),
        )


def _nodes(data):
    """Every object in a JSON-LD block, however it is nested."""
    # A loop rather than recursion: a page can nest deeper than Python's call stack.
    waiting = [data]
    while waiting:
        item = waiting.pop()
        if isinstance(item, dict):
            yield item
            waiting.extend(reversed(item.values()))
        elif isinstance(item, list):
            waiting.extend(reversed(item))


def _first(value):
    if isinstance(value, list):
        value = value[0] if value else None
    return value if isinstance(value, dict) else {}


def _schema_salary(base):
    base = _first(base)
    value = base.get("value")
    if not isinstance(value, dict):
        return None
    low = value.get("minValue", value.get("value"))
    high = value.get("maxValue", low)
    if low is None:
        return None
    unit = str(value.get("unitText", "YEAR")).lower()
    return _yearly(_number(str(low)), _number(str(high)), unit, str(base.get("currency") or "USD"))


def _schema_org(soup):
    for script in soup.find_all("script", type="application/ld+json"):
        try:
            data = json.loads(script.string or "")
        except (json.JSONDecodeError, RecursionError):
            continue
        for node in _nodes(data):
            if node.get("@type") != "JobPosting":
                continue
            address = _first(_first(node.get("jobLocation")).get("address"))
            place = ", ".join(
                str(address[k]) for k in ("addressLocality", "addressRegion", "addressCountry")
                if isinstance(address.get(k), str)
            )
            yield _job(
                str(node.get("title") or ""),
                str(_first(node.get("hiringOrganization")).get("name") or ""),
                place,
                str(node.get("url") or ""),
                _date(str(node.get("datePosted") or "")),
                _schema_salary(node.get("baseSalary")),
            )


def parse(html):
    soup = BeautifulSoup(html, "html.parser")
    jobs = {}
    for job in (*_linkedin(soup), *_schema_org(soup)):
        if job:
            jobs.setdefault(job.key, job)
    return list(jobs.values())
