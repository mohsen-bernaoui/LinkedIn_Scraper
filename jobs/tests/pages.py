"""Made-up result pages with the class names LinkedIn's public search uses."""
import json


def card(title, company, location, salary=None, link=None, when="2026-12-01"):
    pay = f'<span class="job-search-card__salary-info">{salary}</span>' if salary else ""
    href = link or f"https://www.linkedin.com/jobs/view/{abs(hash((title, company))) % 10**10}?trk=x"
    return f"""<li><div class="base-card">
      <a class="base-card__full-link" href="{href}"><span>{title}</span></a>
      <h3 class="base-search-card__title">{title}</h3>
      <h4 class="base-search-card__subtitle"><a class="hidden-nested-link">{company}</a></h4>
      <span class="job-search-card__location">{location}</span>{pay}
      <time class="job-search-card__listdate" datetime="{when}">1 week ago</time>
    </div></li>"""


def results(*cards):
    return f"<html><body><ul>{''.join(cards)}</ul></body></html>".encode()


def advert(**posting):
    data = {"@context": "https://schema.org", "@type": "JobPosting", **posting}
    return f'<html><head><script type="application/ld+json">{json.dumps(data)}</script></head></html>'.encode()
