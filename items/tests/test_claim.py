import pytest
from django.urls import reverse

from items.models import Item, TransitionNotAllowed
from tests.helpers import make_item


@pytest.mark.django_db
def test_claim_marks_an_open_item_claimed_and_notifies_the_owner(student, other_student):
    item = make_item(student, status=Item.Status.OPEN, title="Black wallet")

    item.claim(other_student, "  It has my student ID inside.  ")

    item.refresh_from_db()
    assert item.status == Item.Status.CLAIMED
    assert item.claimed_by == other_student
    assert item.claimed_at is not None
    assert item.claim_note == "It has my student ID inside."
    notice = student.notices.get()
    assert "Black wallet" in notice.message
    assert other_student.username in notice.message


@pytest.mark.django_db
@pytest.mark.parametrize("status", [Item.Status.PENDING, Item.Status.CLAIMED, Item.Status.RETURNED])
def test_only_open_items_can_be_claimed(student, other_student, status):
    item = make_item(student, status=status)

    with pytest.raises(TransitionNotAllowed):
        item.claim(other_student, "Mine.")

    item.refresh_from_db()
    assert item.status == status
    assert item.claimed_by is None


@pytest.mark.django_db
def test_owner_cannot_claim_own_post_and_a_note_is_required(student, other_student):
    item = make_item(student, status=Item.Status.OPEN)

    with pytest.raises(TransitionNotAllowed):
        item.claim(student, "It's mine.")
    with pytest.raises(ValueError):
        item.claim(other_student, "   ")

    item.refresh_from_db()
    assert item.status == Item.Status.OPEN
    assert item.claimed_by is None
    assert not student.notices.exists()


def claim_url(item):
    return reverse("items:claim", args=[item.pk])


@pytest.mark.django_db
def test_claim_endpoint_claims_with_a_valid_note_and_rejects_bad_notes(
    client, student, other_student
):
    item = make_item(student, status=Item.Status.OPEN)
    client.force_login(other_student)

    # Blank note: form error, item stays Open.
    response = client.post(claim_url(item), {"note": "   "})
    assert response.status_code == 200
    assert "This field is required." in response.content.decode()
    item.refresh_from_db()
    assert item.status == Item.Status.OPEN

    # Over 500 characters: form error, item stays Open.
    response = client.post(claim_url(item), {"note": "x" * 501})
    assert response.status_code == 200
    assert "at most 500 characters" in response.content.decode()
    item.refresh_from_db()
    assert item.status == Item.Status.OPEN

    # Exactly 500 characters: claimed, then back to the item page.
    response = client.post(claim_url(item), {"note": "x" * 500})
    assert response.status_code == 302
    assert response.url == reverse("items:detail", args=[item.pk])
    item.refresh_from_db()
    assert item.status == Item.Status.CLAIMED
    assert item.claimed_by == other_student


@pytest.mark.django_db
def test_claim_endpoint_sends_anonymous_users_to_login_and_refuses_the_owner(client, student):
    item = make_item(student, status=Item.Status.OPEN)

    response = client.post(claim_url(item), {"note": "Mine."})
    assert response.status_code == 302
    assert response.url.startswith(reverse("login"))

    client.force_login(student)
    response = client.post(claim_url(item), {"note": "Mine."})
    assert response.status_code == 403

    item.refresh_from_db()
    assert item.status == Item.Status.OPEN
