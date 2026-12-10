"""Suspension blocks exactly three things: creating posts, editing posts and filing reports."""

from datetime import timedelta

import pytest
from django.urls import reverse

from accounts.models import AccountReport
from items.models import Item
from tests.helpers import item_post_data, make_item, make_user


@pytest.mark.django_db
def test_suspended_user_cannot_create_edit_or_report(suspended_client, suspended_student, student):
    own_post = make_item(suspended_student, status=Item.Status.OPEN, title="Original title")

    create = suspended_client.post(reverse("items:create"), item_post_data(title="New post"))
    edit = suspended_client.post(
        reverse("items:edit", args=[own_post.pk]), item_post_data(title="Changed title")
    )
    report = suspended_client.post(
        reverse("accounts:report_user", args=[student.pk]), {"reason": "Spam"}
    )

    assert (create.status_code, edit.status_code, report.status_code) == (403, 403, 403)
    assert not Item.objects.filter(title="New post").exists()
    own_post.refresh_from_db()
    assert (own_post.title, own_post.status) == ("Original title", Item.Status.OPEN)
    assert not AccountReport.objects.exists()


@pytest.mark.django_db
def test_expired_suspension_no_longer_blocks_anything(client, student):
    expired = make_user(suspended_for=timedelta(minutes=-1))
    own_post = make_item(expired, status=Item.Status.OPEN, title="Original title")
    client.force_login(expired)

    create = client.post(reverse("items:create"), item_post_data(title="New post"))
    edit = client.post(
        reverse("items:edit", args=[own_post.pk]), item_post_data(title="Changed title")
    )
    report = client.post(reverse("accounts:report_user", args=[student.pk]), {"reason": "Spam"})

    assert (create.status_code, edit.status_code, report.status_code) == (302, 302, 302)
    assert Item.objects.filter(title="New post", owner=expired).exists()
    own_post.refresh_from_db()
    assert (own_post.title, own_post.status) == ("Changed title", Item.Status.PENDING)
    assert AccountReport.objects.filter(reporter=expired, reported=student).exists()


@pytest.mark.django_db
def test_currently_suspended_page_lists_active_suspensions_and_lift_clears_one(
    admin_client, suspended_student, student
):
    expired = make_user(suspended_for=timedelta(minutes=-1))

    page = admin_client.get(reverse("accounts:suspended_users"))

    assert list(page.context["suspended_users"]) == [suspended_student]
    assert expired.username not in page.content.decode()
    assert student.username not in page.content.decode()

    response = admin_client.post(reverse("accounts:lift_suspension", args=[suspended_student.pk]))

    assert response.status_code == 302
    suspended_student.refresh_from_db()
    assert suspended_student.suspended_until is None
    assert not suspended_student.is_suspended
    assert (
        list(admin_client.get(reverse("accounts:suspended_users")).context["suspended_users"]) == []
    )


@pytest.mark.django_db
def test_suspended_page_explains_until_when(suspended_client):
    response = suspended_client.get(reverse("items:create"))

    assert response.status_code == 403
    assert "Your account is suspended until" in response.content.decode()


@pytest.mark.django_db
def test_permanent_suspension_page_says_permanently(client):
    from accounts.models import PERMANENT_SUSPENSION_UNTIL

    user = make_user()
    user.suspended_until = PERMANENT_SUSPENSION_UNTIL
    user.save()
    client.force_login(user)

    assert "suspended permanently" in client.get(reverse("items:create")).content.decode()


@pytest.mark.django_db
def test_suspended_user_sees_no_edit_or_report_links(suspended_client, suspended_student, student):
    own_post = make_item(suspended_student, status=Item.Status.OPEN)
    others_post = make_item(student, status=Item.Status.OPEN)

    own_page = suspended_client.get(reverse("items:detail", args=[own_post.pk])).content.decode()
    other_page = suspended_client.get(reverse("items:detail", args=[others_post.pk]))

    assert reverse("items:edit", args=[own_post.pk]) not in own_page
    assert reverse("items:delete", args=[own_post.pk]) in own_page
    assert reverse("accounts:report_user", args=[student.pk]) not in other_page.content.decode()
    assert other_page.context["can_claim"]


@pytest.mark.django_db
def test_filing_a_report_while_suspended_is_refused_by_the_model(suspended_student, student):
    from django.core.exceptions import PermissionDenied

    with pytest.raises(PermissionDenied):
        AccountReport.file(suspended_student, student, "Spam")


@pytest.mark.django_db
def test_suspending_leaves_existing_posts_as_they_are(admin_user, student):
    from accounts.models import SuspensionDuration

    statuses = [Item.Status.PENDING, Item.Status.OPEN, Item.Status.RETURNED]
    posts = [make_item(student, status=s) for s in statuses]

    student.suspend(admin_user, SuspensionDuration.SEVEN_DAYS)

    assert [Item.objects.get(pk=p.pk).status for p in posts] == statuses


@pytest.mark.django_db
def test_suspended_user_can_delete_own_post(suspended_client, suspended_student):
    post = make_item(suspended_student, status=Item.Status.OPEN)

    response = suspended_client.post(reverse("items:delete", args=[post.pk]))

    assert response.status_code == 302
    assert not Item.objects.filter(pk=post.pk).exists()


@pytest.mark.django_db
def test_only_admin_can_see_suspended_list_or_lift(client, faculty, student, suspended_student):
    url = reverse("accounts:suspended_users")
    lift = reverse("accounts:lift_suspension", args=[suspended_student.pk])

    assert client.get(url).status_code == 302  # anonymous -> login
    for user in (student, faculty):
        client.force_login(user)
        assert client.get(url).status_code == 403
        assert client.post(lift).status_code == 403
    suspended_student.refresh_from_db()
    assert suspended_student.is_suspended


@pytest.mark.django_db
def test_htmx_lift_returns_empty_body_to_remove_the_row(admin_client, suspended_student):
    response = admin_client.post(
        reverse("accounts:lift_suspension", args=[suspended_student.pk]), HTTP_HX_REQUEST="true"
    )

    assert response.status_code == 200
    assert response.content == b""
    suspended_student.refresh_from_db()
    assert not suspended_student.is_suspended


@pytest.mark.django_db
def test_sidebar_links_to_suspended_list_only_for_admin(client, admin_user, faculty):
    url = reverse("accounts:suspended_users")
    client.force_login(admin_user)
    assert url in client.get(reverse("home")).content.decode()
    client.force_login(faculty)
    assert url not in client.get(reverse("home")).content.decode()


@pytest.mark.django_db
def test_my_posts_hides_edit_while_suspended(suspended_client, suspended_student):
    post = make_item(suspended_student, status=Item.Status.OPEN)

    page = suspended_client.get(reverse("items:my_posts")).content.decode()

    assert reverse("items:edit", args=[post.pk]) not in page
