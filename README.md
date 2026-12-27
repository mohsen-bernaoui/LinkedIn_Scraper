# Salary tracker

[![CI](https://github.com/mohsen-bernaoui/LinkedIn_Scraper/actions/workflows/ci.yml/badge.svg)](https://github.com/mohsen-bernaoui/LinkedIn_Scraper/actions/workflows/ci.yml)

**What does the job pay?** Save a page of job results from your browser, drop it in, and see the salary
range, who pays most and what changed since last time. Django 6, TimescaleDB, BeautifulSoup.

![Salary statistics and the offer check](docs/search.png)

## Features

- **Import saved pages**, several at once. LinkedIn's public search results, plus any page that carries
  schema.org `JobPosting` data (many job boards and career pages do).
- **Comparable numbers:** hourly, monthly and yearly pay all become yearly; currencies are never mixed.
- **Median and middle half** of the published salaries, best paying companies, pay by place.
- **Check an offer:** where does it sit among the published salaries?
- **Track over time:** import again later and only new jobs are added, marked **New**, with a weekly chart.
- **Job hunt list:** mark postings saved, applied or not for me.
- **Export** to CSV or Excel. Cells that would run as spreadsheet formulas are neutralised.

| Start | Postings |
| --- | --- |
| ![Upload screen](docs/home.png) | ![Posting list](docs/postings.png) |

## It does not scrape LinkedIn

LinkedIn's terms forbid automated access, so the app never logs in or crawls. You save pages yourself
with `Ctrl+S`. LinkedIn changes its markup from time to time: if a page yields nothing, the app says so.
The parser is tested against made-up pages that use the public search class names, not against a live page.

## Run it

```bash
docker compose up --build      # http://localhost:8095, with sample data
DEMO=0 docker compose up       # empty
```

The sample companies and adverts are invented. There is no sign-in: it is a tool for one person, and it
only listens on your own machine.

## How it is built

| File | Job |
| --- | --- |
| [`jobs/parsers.py`](jobs/parsers.py) | Saved page to postings. One card at a time, so a salary stays with its job |
| [`jobs/importer.py`](jobs/importer.py) | De-duplicates, refuses a file seen before, records each sighting |
| [`jobs/stats.py`](jobs/stats.py) | Percentiles and weekly buckets, computed by the database |
| `Sighting` in [`jobs/models.py`](jobs/models.py) | A TimescaleDB hypertable keyed by posting and time |

## Test

```bash
docker compose up -d db
pip install -r requirements.txt
python manage.py test          # expects the database on localhost:5432; set DB_PORT to change
```

## History

This began in 2023 as a script that wrote four lists to Excel and matched them by position, which could
put a salary on the wrong job. It was rebuilt as this app.
