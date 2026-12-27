from decimal import Decimal

from django.test import SimpleTestCase

from jobs.parsers import parse, parse_salary

from .pages import advert, card, results


class SalaryTests(SimpleTestCase):
    def test_ranges_and_periods_become_yearly(self):
        salary = parse_salary("$90,000.00/yr - $120,000.00/yr")
        self.assertEqual((salary.low, salary.high, salary.currency), (90000, 120000, "USD"))
        self.assertEqual(parse_salary("$45/hr").low, Decimal(93600))
        self.assertEqual(parse_salary("€3,000 per month").low, 36000)
        self.assertEqual(parse_salary("£50K - £65K").high, 65000)

    def test_text_that_is_not_a_salary_is_ignored(self):
        for text in ["", "Competitive", "$5", "Actively hiring", "$999,999,999,999/yr"]:
            self.assertIsNone(parse_salary(text), text)


class PageTests(SimpleTestCase):
    def test_each_salary_stays_with_its_own_job(self):
        jobs = parse(results(
            card("Java developer", "Alpha", "Tunis"),
            card("Data analyst", "Beta", "Sfax", "$40,000/yr - $50,000/yr"),
            card("QA engineer", "Gamma", "Sousse"),
        ).decode())
        self.assertEqual([j.company for j in jobs], ["Alpha", "Beta", "Gamma"])
        self.assertEqual([j.salary is not None for j in jobs], [False, True, False])
        self.assertEqual(jobs[1].salary.high, 50000)

    def test_tracking_parameters_do_not_make_a_new_job_and_script_links_are_dropped(self):
        same = parse(results(
            card("Dev", "Alpha", "Tunis", link="https://www.linkedin.com/jobs/view/1?trk=a"),
            card("Dev", "Alpha", "Tunis", link="https://www.linkedin.com/jobs/view/1?trk=b"),
        ).decode())
        self.assertEqual(len(same), 1)
        self.assertEqual(parse(results(card("Dev", "A", "B", link="javascript:alert(1)")).decode())[0].url, "")

    def test_reads_schema_org_adverts(self):
        [job] = parse(advert(
            title="Backend engineer", datePosted="2026-11-30",
            hiringOrganization={"@type": "Organization", "name": "Delta"},
            jobLocation={"address": {"addressLocality": "Paris", "addressCountry": "FR"}},
            baseSalary={"currency": "EUR", "value": {"minValue": 4000, "maxValue": 5000, "unitText": "MONTH"}},
        ).decode())
        self.assertEqual((job.company, job.location), ("Delta", "Paris, FR"))
        self.assertEqual((job.salary.low, job.salary.high, job.salary.currency), (48000, 60000, "EUR"))

    def test_broken_data_is_skipped(self):
        self.assertEqual(parse('<script type="application/ld+json">{oops</script><p>hello</p>'), [])


class HostilePageTests(SimpleTestCase):
    """A saved page is a file from a website, so anything in it may be wrong."""

    def test_impossible_numbers_are_ignored(self):
        for value in ["NaN", "Infinity", "-Infinity", "1e999999", {"a": 1}, True]:
            page = advert(title="Dev", baseSalary={"value": {"value": value, "unitText": "YEAR"}})
            self.assertIsNone(parse(page)[0].salary, value)

    def test_text_the_database_cannot_hold_is_removed(self):
        job = parse(advert(title="Dev\x00Ops", hiringOrganization={"name": "Acme\x00"}))[0]
        self.assertEqual((job.title, job.company), ("DevOps", "Acme"))

    def test_deeply_nested_data_does_not_stop_the_import(self):
        nested = "[" * 3000 + "]" * 3000
        page = f'<script type="application/ld+json">{nested}</script>'.encode() + results(card("Dev", "Acme", "Tunis"))
        self.assertEqual([j.title for j in parse(page)], ["Dev"])

    def test_characters_that_break_the_database_or_excel_are_removed(self):
        job = parse(advert(title="Dev\x07 \ud800Lead"))[0]
        self.assertEqual(job.title, "Dev Lead")
