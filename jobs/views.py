import csv

import openpyxl
from django.contrib import messages
from django.core.paginator import Paginator
from django.db.models import Count, Max, Q
from django.http import HttpResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST

from . import stats
from .forms import UploadForm
from .importer import ImportRefused, import_page
from .models import Posting, Search

COLUMNS = ["Title", "Company", "Location", "Salary from", "Salary to", "Currency", "Posted", "Status", "Link"]


def home(request):
    form = UploadForm(request.POST or None, request.FILES or None)
    if request.method == "POST" and form.is_valid():
        search, _ = Search.objects.get_or_create(name=form.cleaned_data["search"].strip())
        for page in form.cleaned_data["pages"]:
            try:
                record = import_page(search, page.name, page.read())
                messages.success(request, f"{page.name}: {record.found} postings, {record.new} new.")
            except ImportRefused as refused:
                messages.error(request, f"{page.name}: {refused}")
        return redirect("search", search.pk)
    searches = Search.objects.annotate(postings_count=Count("postings"), updated=Max("postings__last_seen"))
    return render(request, "jobs/home.html", {"form": form, "searches": searches})


def _filtered(request, search):
    postings = search.postings.all()
    q = request.GET.get("q", "").replace("\x00", "").strip()[:100]
    if q:
        postings = postings.filter(Q(title__icontains=q) | Q(company__icontains=q) | Q(location__icontains=q))
    status = request.GET.get("status", "")
    if status in Posting.Status.values:
        postings = postings.filter(status=status)
    else:
        postings = postings.exclude(status=Posting.Status.DISMISSED)
    if request.GET.get("salary"):
        postings = postings.filter(salary_low__isnull=False)
    if request.GET.get("sort") == "salary":
        from django.db.models import F

        postings = postings.order_by(F("salary_high").desc(nulls_last=True), "title")
    return postings


def search_detail(request, pk):
    search = get_object_or_404(Search, pk=pk)
    currencies = stats.currencies(search)
    currency = request.GET.get("currency") if request.GET.get("currency") in currencies else None
    currency = currency or (currencies[0] if currencies else "")

    offer = percentile = None
    raw = request.GET.get("offer", "").replace(",", "").strip()
    if raw.isdigit() and len(raw) < 10:
        offer = int(raw)
        percentile = stats.offer_percentile(search, currency, offer)

    weekly = stats.weekly(search, currency)
    top = max((w["postings"] for w in weekly), default=0)
    for week in weekly:
        week["height"] = round(100 * week["postings"] / top) if top else 0

    latest = search.imports.first()
    query = request.GET.copy()
    query.pop("page", None)
    return render(request, "jobs/search.html", {
        "search": search,
        "total": search.postings.count(),
        "new_in_latest": latest.new if latest else 0,
        "latest": latest,
        "currencies": currencies,
        "currency": currency,
        "summary": stats.summary(search, currency),
        "companies": stats.by_column(search, currency, "company"),
        "locations": stats.by_column(search, currency, "location"),
        "weekly": weekly,
        "offer": offer,
        "percentile": percentile,
        "page": Paginator(_filtered(request, search), 25).get_page(request.GET.get("page")),
        "statuses": Posting.Status.choices,
        "query": query.urlencode(),
    })


@require_POST
def set_status(request, pk):
    posting = get_object_or_404(Posting, pk=pk)
    status = request.POST.get("status")
    if status in Posting.Status.values:
        posting.status = status
        posting.save(update_fields=["status"])
        messages.success(request, f"“{posting.title}” marked as {posting.get_status_display().lower()}.")
    return redirect("search", posting.search_id)


@require_POST
def delete_search(request, pk):
    search = get_object_or_404(Search, pk=pk)
    search.delete()
    messages.success(request, f"Deleted “{search.name}”.")
    return redirect("home")


def _safe(value):
    """A spreadsheet would run a cell that starts like a formula, and these come from web pages."""
    if isinstance(value, str) and value.startswith(("=", "+", "-", "@", "\t", "\r")):
        return "'" + value
    return value


def _export_rows(postings):
    for p in postings:
        yield [_safe(v) for v in (
            p.title, p.company, p.location, p.salary_low, p.salary_high, p.currency,
            p.posted_on, p.get_status_display(), p.url,
        )]


def export(request, pk, kind):
    search = get_object_or_404(Search, pk=pk)
    postings = _filtered(request, search)
    if kind == "csv":
        response = HttpResponse(content_type="text/csv; charset=utf-8")
        response.write("﻿")  # so Excel reads accents correctly
        writer = csv.writer(response)
        writer.writerow(COLUMNS)
        writer.writerows(_export_rows(postings))
    else:
        book = openpyxl.Workbook()
        sheet = book.active
        sheet.title = "Postings"
        sheet.append(COLUMNS)
        for row in _export_rows(postings):
            sheet.append(row)
        response = HttpResponse(content_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")
        book.save(response)
    response["Content-Disposition"] = f'attachment; filename="postings-{search.pk}.{kind}"'
    return response
