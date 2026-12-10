import pytest
from django.urls import reverse

from items.models import Item
from tests.helpers import make_item

OPEN = Item.Status.OPEN


def titles(client, **params):
    response = client.get(reverse("home"), params)
    assert response.status_code == 200
    return sorted(item.title for item in response.context["items"])


@pytest.mark.django_db
def test_search_and_filters_each_narrow_results_and_combine(client, student):
    make_item(
        student,
        status=OPEN,
        title="Black umbrella",
        type=Item.Type.FOUND,
        location=Item.Location.LIBRARY,
    )
    make_item(
        student,
        status=OPEN,
        title="Water bottle",
        type=Item.Type.LOST,
        description="Steel, has an umbrella sticker",
        location=Item.Location.GYM,
    )
    make_item(
        student,
        status=OPEN,
        title="Calculator",
        type=Item.Type.FOUND,
        location=Item.Location.GYM,
        location_details="Umbrella stand by the door",
    )
    make_item(
        student,
        status=OPEN,
        title="Scarf",
        type=Item.Type.LOST,
        location=Item.Location.STUDENT_CENTER,
    )

    # Free text: title, description and location details, case-insensitive.
    assert titles(client, q="UMBRELLA") == ["Black umbrella", "Calculator", "Water bottle"]
    # Free text also matches the location's display label, not just its stored code.
    assert titles(client, q="student center") == ["Scarf"]
    # Each filter on its own.
    assert titles(client, type="LOST") == ["Scarf", "Water bottle"]
    assert titles(client, location="GYM") == ["Calculator", "Water bottle"]
    # Combined: every filter must hold.
    assert titles(client, q="umbrella", location="GYM") == ["Calculator", "Water bottle"]
    assert titles(client, q="umbrella", location="GYM", type="FOUND") == ["Calculator"]
    # Unknown values are ignored rather than breaking the page.
    assert titles(client, type="BOGUS", location="MOON") == [
        "Black umbrella",
        "Calculator",
        "Scarf",
        "Water bottle",
    ]


@pytest.mark.django_db
def test_tag_filter_matches_any_selected_tag_and_lists_each_item_once(client, student):
    make_item(student, status=OPEN, title="Car keys", tags=("Keys",))
    make_item(student, status=OPEN, title="Key wallet", tags=("Keys", "Wallet"))
    make_item(student, status=OPEN, title="Brown wallet", tags=("Wallet",))
    make_item(student, status=OPEN, title="Laptop", tags=("Electronics",))

    assert titles(client, tag="Keys") == ["Car keys", "Key wallet"]
    # Any selected tag matches, and the item with both tags appears exactly once.
    assert titles(client, tag=["Keys", "Wallet"]) == ["Brown wallet", "Car keys", "Key wallet"]
    # Tags combine with the other filters.
    assert titles(client, tag=["Keys", "Wallet"], q="wallet") == ["Brown wallet", "Key wallet"]
    # An unknown tag name is ignored, leaving the known ones in effect.
    assert titles(client, tag=["Keys", "Nope"]) == ["Car keys", "Key wallet"]


@pytest.mark.django_db
def test_status_defaults_to_active_and_never_includes_pending(client, student):
    for status in Item.Status:
        make_item(student, status=status, title=status.label)

    # Default (no status, or an unknown one) is Active: Open and Claimed.
    assert titles(client) == ["Claimed", "Open"]
    assert titles(client, status="ACTIVE") == ["Claimed", "Open"]
    assert titles(client, status="BOGUS") == ["Claimed", "Open"]
    # Single statuses.
    assert titles(client, status="OPEN") == ["Open"]
    assert titles(client, status="CLAIMED") == ["Claimed"]
    assert titles(client, status="RETURNED") == ["Returned"]
    # All means every public status; Pending is never a choice.
    assert titles(client, status="ALL") == ["Claimed", "Open", "Returned"]
    assert titles(client, status="PENDING") == ["Claimed", "Open"]
