from datetime import timedelta

import pytest
from django.urls import reverse
from django.utils import timezone

from items.models import Item
from tests.helpers import make_item

QUEUE = reverse("items:review_queue")


@pytest.mark.django_db
def test_queue_is_for_faculty_and_admin_only(client, student, faculty, admin_user):
    assert client.get(QUEUE).url.startswith(reverse("login"))
    client.force_login(student)
    assert client.get(QUEUE).status_code == 403
    for reviewer in (faculty, admin_user):
        client.force_login(reviewer)
        assert client.get(QUEUE).status_code == 200


@pytest.mark.django_db
def test_queue_lists_others_pending_posts_oldest_first_as_full_cards(
    faculty_client, faculty, student, other_student
):
    newer = make_item(
        student, title="Newer pending", description="Has a red strap.", tags=("Bags", "Keys")
    )
    older = make_item(other_student, title="Older pending")
    Item.objects.filter(pk=older.pk).update(created=timezone.now() - timedelta(days=1))
    make_item(faculty, title="My own pending")
    make_item(student, title="Already open", status=Item.Status.OPEN)

    response = faculty_client.get(QUEUE)

    assert [i.title for i in response.context["items"]] == ["Older pending", "Newer pending"]
    html = response.content.decode()
    assert f'id="review-card-{newer.pk}"' in html
    assert "Has a red strap." in html
    assert "Bags" in html and "Keys" in html
    assert student.username in html
    assert f'hx-post="{reverse("items:approve", args=[newer.pk])}"' in html
    assert f'hx-post="{reverse("items:reject", args=[newer.pk])}"' in html
    assert 'name="reason"' in html


@pytest.mark.django_db
def test_approve_refuses_get_and_already_open_items(faculty_client, student):
    item = make_item(student, status=Item.Status.OPEN)
    url = reverse("items:approve", args=[item.pk])

    assert faculty_client.get(url).status_code == 405
    assert faculty_client.post(url).status_code == 403


@pytest.mark.django_db
def test_htmx_approve_updates_the_sidebar_count_out_of_band(faculty_client, student):
    first = make_item(student)
    make_item(student)

    response = faculty_client.post(
        reverse("items:approve", args=[first.pk]), HTTP_HX_REQUEST="true"
    )

    html = response.content.decode()
    assert 'id="pending-review-count"' in html
    assert 'hx-swap-oob="true"' in html
    assert ">1</span>" in html


@pytest.mark.django_db
def test_moderation_sidebar_and_count_only_for_faculty_and_admin(
    client, student, faculty, admin_user, other_student
):
    make_item(student)
    make_item(other_student)
    make_item(faculty)  # a reviewer's own post isn't counted for them

    client.force_login(student)
    html = client.get(reverse("home")).content.decode()
    assert "Moderation" not in html
    assert QUEUE not in html

    client.force_login(faculty)
    response = client.get(reverse("home"))
    assert response.context["pending_review_count"] == 2
    assert f'href="{QUEUE}"' in response.content.decode()

    client.force_login(admin_user)
    assert client.get(reverse("home")).context["pending_review_count"] == 3

    client.logout()
    assert "Moderation" not in client.get(reverse("home")).content.decode()
