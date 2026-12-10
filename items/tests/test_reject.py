from pathlib import Path

import pytest
from django.urls import reverse

from items.models import Item, TransitionNotAllowed
from tests.helpers import image_upload, make_item


@pytest.mark.django_db
def test_reject_deletes_the_post_and_photo_and_notifies_the_owner(
    media_root, student, faculty, other_student
):
    item = make_item(student, title="Blue umbrella", photo=image_upload("PNG"))
    photo_path = Path(item.photo.path)

    item.reject(faculty, "Please add a clearer description.")

    assert not Item.objects.filter(pk=item.pk).exists()
    assert not photo_path.exists()
    notice = student.notices.get()
    assert "Blue umbrella" in notice.message
    assert "Please add a clearer description." in notice.message
    assert notice.read is False


@pytest.mark.django_db
@pytest.mark.parametrize("reason", ["", "   "])
def test_reject_requires_a_reason(student, faculty, reason):
    item = make_item(student)

    with pytest.raises(ValueError):
        item.reject(faculty, reason)

    assert Item.objects.filter(pk=item.pk).exists()
    assert not student.notices.exists()


@pytest.mark.django_db
def test_reject_refuses_own_post_non_pending_and_students(student, faculty, other_student):
    own = make_item(faculty)
    open_item = make_item(student, status=Item.Status.OPEN)
    pending = make_item(student)

    with pytest.raises(TransitionNotAllowed):
        own.reject(faculty, "Spam")
    with pytest.raises(TransitionNotAllowed):
        open_item.reject(faculty, "Spam")
    with pytest.raises(TransitionNotAllowed):
        pending.reject(other_student, "Spam")

    assert Item.objects.filter(pk__in=[own.pk, open_item.pk, pending.pk]).count() == 3
    assert not student.notices.exists() and not faculty.notices.exists()


def reject_url(item):
    return reverse("items:reject", args=[item.pk])


@pytest.mark.django_db
def test_reject_endpoint_htmx_removes_card_plain_post_redirects_blank_reason_errors(
    client, student, faculty
):
    client.force_login(faculty)

    # HTMX: the item is rejected and the response carries no card, so the swap removes it.
    via_htmx = make_item(student, status=Item.Status.PENDING)
    response = client.post(
        reject_url(via_htmx), {"reason": "Duplicate post"}, HTTP_HX_REQUEST="true"
    )
    assert response.status_code == 200
    assert f'id="review-card-{via_htmx.pk}"' not in response.content.decode()
    assert not Item.objects.filter(pk=via_htmx.pk).exists()

    # Plain POST (no JavaScript): rejected, then back to the queue.
    via_form = make_item(student, status=Item.Status.PENDING)
    response = client.post(reject_url(via_form), {"reason": "Not a lost item"})
    assert response.status_code == 302
    assert response.url == reverse("items:review_queue")
    assert not Item.objects.filter(pk=via_form.pk).exists()
    assert student.notices.count() == 2

    # Blank reason over HTMX: the card comes back with an error and nothing is deleted.
    blank = make_item(student, status=Item.Status.PENDING)
    response = client.post(reject_url(blank), {"reason": "  "}, HTTP_HX_REQUEST="true")
    assert response.status_code == 200
    body = response.content.decode()
    assert f'id="review-card-{blank.pk}"' in body
    assert "reason is required" in body

    # Blank reason as a plain POST: back to the queue with an error message, nothing deleted.
    response = client.post(reject_url(blank), {"reason": ""}, follow=True)
    assert "reason is required" in response.content.decode()
    assert Item.objects.filter(pk=blank.pk).exists()
    assert student.notices.count() == 2

    # A Student is refused and nothing changes.
    client.force_login(student)
    pending = make_item(faculty, status=Item.Status.PENDING)
    response = client.post(reject_url(pending), {"reason": "Spam"})
    assert response.status_code == 403
    assert Item.objects.filter(pk=pending.pk).exists()


@pytest.mark.django_db
def test_htmx_reject_updates_the_sidebar_count_out_of_band(faculty_client, student):
    first = make_item(student)
    make_item(student)

    response = faculty_client.post(
        reject_url(first), {"reason": "Duplicate"}, HTTP_HX_REQUEST="true"
    )

    body = response.content.decode()
    assert 'id="pending-review-count"' in body and 'hx-swap-oob="true"' in body
    assert ">1<" in body


@pytest.mark.django_db
def test_reject_refuses_get(faculty_client, student):
    item = make_item(student)
    assert faculty_client.get(reject_url(item)).status_code == 405
    assert Item.objects.filter(pk=item.pk).exists()
