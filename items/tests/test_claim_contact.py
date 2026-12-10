import pytest
from django.urls import reverse

from items.models import Item
from tests.helpers import make_item, make_user

NOTE = "Scratched corner and a sticker of a fox on the lid."


@pytest.fixture
def people(db):
    return {
        "owner": make_user(email="poster.person@example.edu"),
        "claimant": make_user(email="claimant.person@example.edu"),
        "bystander": make_user(),
    }


def claimed_item(people, status):
    item = make_item(people["owner"], status=Item.Status.OPEN)
    item.claim(people["claimant"], NOTE)
    if status == Item.Status.RETURNED:
        Item.objects.filter(pk=item.pk).update(status=status)
    return item


def detail_page(client, item, viewer=None):
    if viewer is not None:
        client.force_login(viewer)
    response = client.get(reverse("items:detail", args=[item.pk]))
    assert response.status_code == 200
    return response.content.decode()


@pytest.mark.django_db
@pytest.mark.parametrize("status", [Item.Status.CLAIMED, Item.Status.RETURNED])
def test_contact_details_are_shown_only_to_the_poster_and_claimant(client, people, status):
    item = claimed_item(people, status)
    owner_email, claimant_email = people["owner"].email, people["claimant"].email

    # The poster sees who claimed it, their email and their note.
    page = detail_page(client, item, people["owner"])
    assert people["claimant"].username in page
    assert claimant_email in page
    assert NOTE in page

    # The claimant sees the poster's email.
    page = detail_page(client, item, people["claimant"])
    assert owner_email in page

    # Anyone else, logged in or not, sees neither email nor the note.
    for viewer in (people["bystander"], None):
        client.logout()
        page = detail_page(client, item, viewer)
        assert owner_email not in page
        assert claimant_email not in page
        assert NOTE not in page
