import re
from datetime import timedelta

from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase
from django.utils import timezone

from jobs import stats
from jobs.importer import ImportRefused, import_page
from jobs.models import Posting, Search, Sighting

from .pages import card, results

ALPHA = card("Java developer", "Alpha", "Tunis", "$40,000/yr", link="https://x.test/jobs/1")
BETA = card("Data analyst", "Beta", "Sfax", "$60,000/yr", link="https://x.test/jobs/2")
GAMMA = card("QA engineer", "Gamma", "Sousse", link="https://x.test/jobs/3")


class ImportTests(TestCase):
    def setUp(self):
        self.search = Search.objects.create(name="Developers")

    def test_importing_later_adds_only_what_is_new_and_keeps_history(self):
        week = timedelta(days=7)
        import_page(self.search, "a.html", results(ALPHA, BETA), now=timezone.now() - week)
        second = import_page(self.search, "b.html", results(ALPHA, GAMMA))
        self.assertEqual((second.found, second.new), (2, 1))
        self.assertEqual(Posting.objects.count(), 3)
        self.assertEqual(Sighting.objects.count(), 4)
        self.assertEqual([w["postings"] for w in stats.weekly(self.search, "USD")], [2, 2])

    def test_the_same_file_twice_is_refused_and_changes_nothing(self):
        import_page(self.search, "a.html", results(ALPHA))
        with self.assertRaises(ImportRefused):
            import_page(self.search, "a.html", results(ALPHA))
        self.assertEqual(Sighting.objects.count(), 1)

    def test_a_page_without_jobs_is_refused(self):
        with self.assertRaises(ImportRefused):
            import_page(self.search, "x.html", b"<html>nothing here</html>")

    def test_a_salary_that_disappears_is_kept(self):
        import_page(self.search, "a.html", results(ALPHA), now=timezone.now() - timedelta(days=1))
        import_page(self.search, "b.html", results(card("Java developer", "Alpha", "Tunis", link="https://x.test/jobs/1")))
        self.assertEqual(Posting.objects.get().salary_low, 40000)

    def test_statistics_use_one_currency_at_a_time(self):
        euro = card("Ops", "Delta", "Paris", "€90,000/yr", link="https://x.test/jobs/4")
        import_page(self.search, "a.html", results(ALPHA, BETA, GAMMA, euro))
        self.assertEqual(stats.currencies(self.search), ["USD", "EUR"])
        summary = stats.summary(self.search, "USD")
        self.assertEqual((summary["with_salary"], summary["median"]), (2, 50000))
        self.assertEqual(stats.offer_percentile(self.search, "USD", 45000), 50)
        self.assertEqual(stats.by_column(self.search, "USD", "company")[0]["label"], "Beta")


class PageTests(TestCase):
    def upload(self, *cards, name="a.html", search="Developers"):
        return self.client.post("/", {"search": search, "pages": SimpleUploadedFile(name, results(*cards))}, follow=True)

    def test_upload_shows_the_statistics_and_the_offer_check(self):
        response = self.upload(ALPHA, BETA, GAMMA)
        self.assertContains(response, "3 postings, 3 new")
        self.assertContains(response, "50,000")
        url = response.redirect_chain[-1][0]
        self.assertContains(self.client.get(url, {"offer": "60000"}), "<strong>100%</strong>")

    def test_dismissed_postings_leave_the_list(self):
        url = self.upload(ALPHA, BETA).redirect_chain[-1][0]
        alpha = Posting.objects.get(company="Alpha")
        self.client.post(f"/postings/{alpha.pk}/status/", {"status": "dismissed"})
        self.assertNotContains(self.client.get(url), "Status of Java developer")
        self.assertContains(self.client.get(url, {"status": "dismissed"}), "Status of Java developer")

    def test_exports_cannot_run_formulas(self):
        self.upload(card('=HYPERLINK("http://evil")', "Alpha", "Tunis", link="https://x.test/jobs/9"))
        search = Search.objects.get()
        csv = self.client.get(f"/searches/{search.pk}/export.csv").content.decode()
        self.assertIn("'=HYPERLINK", csv)
        self.assertEqual(self.client.get(f"/searches/{search.pk}/export.xlsx").status_code, 200)

    def test_page_text_is_escaped(self):
        response = self.upload(card("&lt;img src=x onerror=alert(1)&gt;", "Alpha", "Tunis", link="https://x.test/j/7"))
        self.assertNotContains(response, "<img src=x")

    def test_deleting_a_search_removes_its_history(self):
        self.upload(ALPHA)
        self.client.post(f"/searches/{Search.objects.get().pk}/delete/")
        self.assertEqual((Posting.objects.count(), Sighting.objects.count()), (0, 0))

    def test_changes_need_a_post(self):
        self.upload(ALPHA)
        self.assertEqual(self.client.get(f"/searches/{Search.objects.get().pk}/delete/").status_code, 405)


class HostileRequestTests(TestCase):
    def test_a_nul_byte_in_a_filter_is_not_a_server_error(self):
        search = Search.objects.create(name="Developers")
        import_page(search, "a.html", results(ALPHA))
        for url in (f"/searches/{search.pk}/?q=%00", f"/searches/{search.pk}/export.csv?q=a%00b"):
            self.assertEqual(self.client.get(url).status_code, 200, url)


class FormErrorTests(TestCase):
    def test_every_message_a_field_points_to_exists(self):
        page = self.client.post("/", {"search": ""}).content.decode()
        for ids in re.findall(r'aria-describedby="([^"]+)"', page):
            for one in ids.split():
                self.assertIn(f'id="{one}"', page)
        self.assertIn("autofocus", page)
