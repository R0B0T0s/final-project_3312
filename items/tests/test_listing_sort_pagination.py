import html
import re
from datetime import timedelta
from urllib.parse import parse_qs, urlsplit

import pytest
from django.urls import reverse
from django.utils import timezone

from items.models import Item
from tests.helpers import make_item

OPEN = Item.Status.OPEN
L = Item.Location


def ordered_titles(client, **params):
    response = client.get(reverse("home"), params)
    assert response.status_code == 200
    return [item.title for item in response.context["items"]]


@pytest.mark.django_db
def test_each_sort_order(client, student):
    now = timezone.now()
    # (title, location, days ago posted)
    for title, location, days in [
        ("banana", L.STUDENT_CENTER, 2),
        ("Apple", L.PARKING, 1),
        ("cherry", L.CLASSROOM_BUILDING, 3),
    ]:
        item = make_item(student, status=OPEN, title=title, location=location)
        Item.objects.filter(pk=item.pk).update(created=now - timedelta(days=days))

    newest = ["Apple", "banana", "cherry"]
    assert ordered_titles(client) == newest
    assert ordered_titles(client, sort="newest") == newest
    assert ordered_titles(client, sort="oldest") == ["cherry", "banana", "Apple"]
    # Title A–Z ignores case.
    assert ordered_titles(client, sort="title") == ["Apple", "banana", "cherry"]
    # Location A–Z follows the display label, not the stored code.
    assert ordered_titles(client, sort="location") == ["cherry", "Apple", "banana"]
    # An unknown sort falls back to newest.
    assert ordered_titles(client, sort="bogus") == newest


@pytest.mark.django_db
def test_results_are_paginated_twelve_per_page(client, student):
    for n in range(1, 14):
        make_item(student, status=OPEN, title=f"Item {n:02}")

    page_one = ordered_titles(client, sort="title")
    assert page_one == [f"Item {n:02}" for n in range(1, 13)]
    assert ordered_titles(client, sort="title", page=2) == ["Item 13"]
    # Past the end shows the last page; junk shows the first.
    assert ordered_titles(client, sort="title", page=99) == ["Item 13"]
    assert ordered_titles(client, sort="title", page="abc") == page_one


def page_links(response):
    """{page number: query params} for each link in the pagination nav."""
    nav = re.search(r'<nav aria-label="Pagination".*?</nav>', response.content.decode(), re.S)
    assert nav, "no pagination nav"
    links = {}
    for href in re.findall(r'href="([^"]*)"', nav.group(0)):
        params = parse_qs(urlsplit(html.unescape(href)).query)
        links[params.pop("page", ["1"])[0]] = params
    return links


@pytest.mark.django_db
def test_page_links_keep_the_filters_and_sort(client, student):
    for n in range(13):
        make_item(
            student,
            status=OPEN,
            title=f"Blue mug {n}",
            type=Item.Type.LOST,
            location=L.GYM,
            tags=("Keys", "Wallet"),
        )
    params = {
        "q": "blue",
        "type": "LOST",
        "tag": ["Keys", "Wallet"],
        "location": "GYM",
        "status": "ALL",
        "sort": "title",
    }
    kept = {
        "q": ["blue"],
        "type": ["LOST"],
        "tag": ["Keys", "Wallet"],
        "location": ["GYM"],
        "status": ["ALL"],
        "sort": ["title"],
    }

    first = client.get(reverse("home"), params)
    assert page_links(first)["2"] == kept

    second = client.get(reverse("home"), {**params, "page": 2})
    assert page_links(second)["1"] == kept


@pytest.mark.django_db
def test_toolbar_sort_select_reflects_the_url(client):
    html_ = client.get(reverse("home")).content.decode()
    assert 'name="sort"' in html_
    assert '<option value="newest" selected>' in html_

    html_ = client.get(reverse("home"), {"sort": "location"}).content.decode()
    assert '<option value="location" selected>' in html_


@pytest.mark.django_db
def test_chip_and_clear_all_links_keep_the_sort_and_reset_the_page(client, student):
    for _n in range(13):
        make_item(student, status=OPEN, type=Item.Type.LOST)
    response = client.get(reverse("home"), {"type": "LOST", "sort": "oldest", "page": 2})
    page = response.content.decode()

    chip = re.search(r'href="([^"]*)" aria-label="Remove filter Lost"', page).group(1)
    assert parse_qs(urlsplit(html.unescape(chip)).query) == {"sort": ["oldest"]}
    clear = re.search(r'href="([^"]*)" data-clear-all', page).group(1)
    assert parse_qs(urlsplit(html.unescape(clear)).query) == {"sort": ["oldest"]}


@pytest.mark.django_db
def test_htmx_results_partial_includes_pagination(client, student):
    for _n in range(13):
        make_item(student, status=OPEN)
    partial = client.get(
        reverse("home"), {"page": 2}, HTTP_HX_REQUEST="true", HTTP_HX_TARGET="results"
    )
    assert len(partial.context["items"]) == 1
    assert page_links(partial)["1"] == {}


@pytest.mark.django_db
def test_single_page_has_no_pagination_nav(client, student):
    make_item(student, status=OPEN)
    assert 'aria-label="Pagination"' not in client.get(reverse("home")).content.decode()
