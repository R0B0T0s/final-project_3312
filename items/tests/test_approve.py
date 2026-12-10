import pytest
from django.urls import reverse

from items.models import Item, TransitionNotAllowed
from tests.helpers import make_item


@pytest.mark.django_db
def test_approve_opens_a_pending_post_and_refuses_bad_cases(student, faculty, other_student):
    item = make_item(student, status=Item.Status.PENDING)

    item.approve(faculty)

    item.refresh_from_db()
    assert item.status == Item.Status.OPEN

    # Only Pending posts can be approved.
    with pytest.raises(TransitionNotAllowed):
        item.approve(faculty)

    # Reviewers can't approve their own post.
    own = make_item(faculty, status=Item.Status.PENDING)
    with pytest.raises(TransitionNotAllowed):
        own.approve(faculty)
    own.refresh_from_db()
    assert own.status == Item.Status.PENDING

    # Students can't approve at all.
    other = make_item(student, status=Item.Status.PENDING)
    with pytest.raises(TransitionNotAllowed):
        other.approve(other_student)
    other.refresh_from_db()
    assert other.status == Item.Status.PENDING


def url(item):
    return reverse("items:approve", args=[item.pk])


@pytest.mark.django_db
def test_approve_endpoint_htmx_removes_card_plain_post_redirects_students_refused(
    client, student, faculty
):
    # HTMX: the item is approved and the response carries no card, so the swap removes it.
    client.force_login(faculty)
    via_htmx = make_item(student, status=Item.Status.PENDING)
    response = client.post(url(via_htmx), HTTP_HX_REQUEST="true")
    assert response.status_code == 200
    assert f'id="review-card-{via_htmx.pk}"' not in response.content.decode()
    via_htmx.refresh_from_db()
    assert via_htmx.status == Item.Status.OPEN

    # Plain POST (no JavaScript): approved, then back to the queue.
    via_form = make_item(student, status=Item.Status.PENDING)
    response = client.post(url(via_form))
    assert response.status_code == 302
    assert response.url == reverse("items:review_queue")
    via_form.refresh_from_db()
    assert via_form.status == Item.Status.OPEN

    # A Student is refused and nothing changes.
    client.force_login(student)
    pending = make_item(faculty, status=Item.Status.PENDING)
    response = client.post(url(pending))
    assert response.status_code == 403
    pending.refresh_from_db()
    assert pending.status == Item.Status.PENDING
