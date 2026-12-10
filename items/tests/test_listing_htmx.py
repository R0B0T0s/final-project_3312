import re
from urllib.parse import parse_qs, urlsplit

import pytest
from django.urls import reverse

from items.models import Item
from tests.helpers import make_item

HTMX_RESULTS = {"HTTP_HX_REQUEST": "true", "HTTP_HX_TARGET": "results"}


@pytest.mark.django_db
def test_htmx_toolbar_request_gets_only_the_results_partial(client, student):
    make_item(student, status=Item.Status.OPEN, title="Red mittens")

    partial = client.get(reverse("home"), {"q": "mittens"}, **HTMX_RESULTS)
    html = partial.content.decode()
    assert "Red mittens" in html
    assert 'id="filters"' not in html
    assert "<nav" not in html
    assert "HX-Request" in partial["Vary"]

    full = client.get(reverse("home"), {"q": "mittens"})
    html = full.content.decode()
    assert "Red mittens" in html
    assert 'id="filters"' in html
    assert 'id="results"' in html
    assert "<nav" in html


@pytest.mark.django_db
def test_other_htmx_requests_such_as_boosted_chip_links_get_the_full_page(client):
    html = client.get(
        reverse("home"), HTTP_HX_REQUEST="true", HTTP_HX_BOOSTED="true", HTTP_HX_TARGET="listing"
    ).content.decode()
    assert 'id="listing"' in html
    assert 'id="filters"' in html


@pytest.mark.django_db
def test_toolbar_is_wired_for_htmx_and_reflects_the_url(client):
    html = client.get(
        reverse("home"),
        {"q": "blue", "type": "LOST", "tag": ["Keys"], "location": "GYM", "status": "RETURNED"},
    ).content.decode()

    assert 'hx-target="#results"' in html
    assert 'hx-push-url="true"' in html
    assert "delay:300ms" in html
    assert 'name="q"' in html and 'value="blue"' in html
    assert 'id="type-LOST" value="LOST" checked' in html
    assert re.search(r'<input type="checkbox" name="tag" value="Keys"[^>]* checked>', html)
    assert not re.search(r'<input type="checkbox" name="tag" value="Wallet"[^>]* checked>', html)
    assert '<option value="GYM" selected>' in html
    assert '<option value="RETURNED" selected>' in html


@pytest.mark.django_db
def test_toolbar_defaults_to_all_types_and_active_status(client):
    html = client.get(reverse("home")).content.decode()
    assert 'id="type-all" value="" checked' in html
    assert '<option value="ACTIVE" selected>' in html


def chip_links(html):
    """``{chip label: parsed query of its remove link}`` from the rendered page."""
    links = {}
    pattern = r'data-chip>(.*?)\s*<a class="text-decoration-none ms-1" href="([^"]*)"'
    for label, href in re.findall(pattern, html, re.S):
        links[label.strip()] = parse_qs(urlsplit(href.replace("&amp;", "&")).query)
    return links


@pytest.mark.django_db
def test_chips_remove_one_filter_and_keep_the_others(client):
    params = {
        "q": "blue",
        "type": "LOST",
        "tag": ["Keys", "Wallet"],
        "location": "GYM",
        "status": "RETURNED",
    }
    html = client.get(reverse("home"), params).content.decode()
    links = chip_links(html)

    full = {
        "q": ["blue"],
        "type": ["LOST"],
        "tag": ["Keys", "Wallet"],
        "location": ["GYM"],
        "status": ["RETURNED"],
    }
    assert set(links) == {"“blue”", "Lost", "Keys", "Wallet", "Gym", "Status: returned"}
    assert links["“blue”"] == {k: v for k, v in full.items() if k != "q"}
    assert links["Lost"] == {k: v for k, v in full.items() if k != "type"}
    assert links["Keys"] == {**full, "tag": ["Wallet"]}
    assert links["Wallet"] == {**full, "tag": ["Keys"]}
    assert links["Gym"] == {k: v for k, v in full.items() if k != "location"}
    assert links["Status: returned"] == {k: v for k, v in full.items() if k != "status"}
    # Clear all is a plain link back to the unfiltered listing.
    assert f'href="{reverse("home")}" data-clear-all' in html
    # The links are boosted to refresh toolbar and results together, but work without JS.
    assert 'hx-boost="true" hx-target="#listing"' in html


@pytest.mark.django_db
def test_no_chips_for_defaults_or_invalid_values(client):
    html = client.get(
        reverse("home"), {"status": "ACTIVE", "type": "BOGUS", "tag": "Nope", "q": "  "}
    ).content.decode()
    assert chip_links(html) == {}
    assert "data-clear-all" not in html


@pytest.mark.django_db
def test_filtered_empty_state_offers_clear_all(client, student):
    make_item(student, status=Item.Status.OPEN, title="Umbrella")
    html = client.get(reverse("home"), {"q": "zebra"}).content.decode()
    assert "No items match these filters." in html
    assert "Clear all filters" in html
