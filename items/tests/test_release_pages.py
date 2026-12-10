import pytest
from django.urls import reverse

from items.models import Item
from tests.helpers import make_item, make_suspended_user, make_user


def claimed_item(owner, claimant):
    item = make_item(owner, status=Item.Status.OPEN, title="Silver keys")
    item.claim(claimant, "My keyring has a red tag.")
    return item


def release_url(item):
    return reverse("items:release_claim", args=[item.pk])


def returned_url(item):
    return reverse("items:mark_returned", args=[item.pk])


@pytest.mark.django_db
def test_anonymous_users_are_sent_to_login(client, student, other_student):
    item = claimed_item(student, other_student)

    for url in (release_url(item), returned_url(item)):
        response = client.post(url)
        assert response.status_code == 302
        assert response.url.startswith(reverse("login"))

    item.refresh_from_db()
    assert item.status == Item.Status.CLAIMED


@pytest.mark.django_db
def test_endpoints_are_post_only(client, student, other_student):
    item = claimed_item(student, other_student)
    client.force_login(student)

    assert client.get(release_url(item)).status_code == 405
    assert client.get(returned_url(item)).status_code == 405


@pytest.mark.django_db
def test_claimant_cancel_goes_back_to_my_claims(client, student, other_student):
    item = claimed_item(student, other_student)
    client.force_login(other_student)

    response = client.post(release_url(item))

    assert response.status_code == 302
    assert response.url == reverse("items:my_claims")
    item.refresh_from_db()
    assert item.status == Item.Status.OPEN
    # The cancelled item no longer appears in My claims.
    page = client.get(reverse("items:my_claims")).content.decode()
    assert f'data-item="{item.pk}"' not in page


@pytest.mark.django_db
@pytest.mark.parametrize("actor", ["owner", "admin"])
def test_owner_or_admin_release_returns_to_the_item(
    client, student, other_student, admin_user, actor
):
    item = claimed_item(student, other_student)
    client.force_login({"owner": student, "admin": admin_user}[actor])

    response = client.post(release_url(item))

    assert response.status_code == 302
    assert response.url == reverse("items:detail", args=[item.pk])
    item.refresh_from_db()
    assert item.status == Item.Status.OPEN


@pytest.mark.django_db
def test_third_parties_are_refused_and_claimant_cannot_mark_returned(
    client, student, other_student
):
    item = claimed_item(student, other_student)

    client.force_login(make_user())
    assert client.post(release_url(item)).status_code == 403
    assert client.post(returned_url(item)).status_code == 403

    client.force_login(other_student)
    assert client.post(returned_url(item)).status_code == 403

    item.refresh_from_db()
    assert item.status == Item.Status.CLAIMED


@pytest.mark.django_db
def test_release_and_returned_are_refused_on_open_items(client, student):
    item = make_item(student, status=Item.Status.OPEN)
    client.force_login(student)

    assert client.post(release_url(item)).status_code == 403
    assert client.post(returned_url(item)).status_code == 403


@pytest.mark.django_db
@pytest.mark.parametrize("actor", ["owner", "admin"])
def test_owner_or_admin_marks_returned(client, student, other_student, admin_user, actor):
    item = claimed_item(student, other_student)
    client.force_login({"owner": student, "admin": admin_user}[actor])

    response = client.post(returned_url(item))

    assert response.status_code == 302
    assert response.url == reverse("items:detail", args=[item.pk])
    item.refresh_from_db()
    assert item.status == Item.Status.RETURNED


@pytest.mark.django_db
def test_suspended_users_can_still_finish_or_undo_hand_offs(client, other_student):
    suspended_owner = make_suspended_user()
    suspended_claimant = make_suspended_user()

    item = claimed_item(suspended_owner, other_student)
    client.force_login(suspended_owner)
    client.post(returned_url(item))
    item.refresh_from_db()
    assert item.status == Item.Status.RETURNED

    item = claimed_item(other_student, suspended_claimant)
    client.force_login(suspended_claimant)
    client.post(release_url(item))
    item.refresh_from_db()
    assert item.status == Item.Status.OPEN


def detail_page(client, item):
    return client.get(reverse("items:detail", args=[item.pk])).content.decode()


@pytest.mark.django_db
def test_detail_page_shows_each_person_the_right_buttons(
    client, student, other_student, admin_user
):
    item = claimed_item(student, other_student)

    client.force_login(student)
    page = detail_page(client, item)
    assert "Mark returned" in page and "Release claim" in page
    assert "Cancel my claim" not in page

    client.force_login(other_student)
    page = detail_page(client, item)
    assert "Cancel my claim" in page
    assert "Mark returned" not in page and "Release claim" not in page

    client.force_login(admin_user)
    page = detail_page(client, item)
    assert "Mark returned" in page and "Release claim" in page

    client.force_login(make_user())
    page = detail_page(client, item)
    assert 'id="claim-actions"' not in page

    client.logout()
    assert 'id="claim-actions"' not in detail_page(client, item)

    # Once Returned there is nothing left to release or mark.
    item.mark_returned(student)
    client.force_login(student)
    assert 'id="claim-actions"' not in detail_page(client, item)


@pytest.mark.django_db
def test_my_claims_offers_cancel_only_while_claimed(client, student, other_student):
    item = claimed_item(student, other_student)
    client.force_login(other_student)

    assert "Cancel my claim" in client.get(reverse("items:my_claims")).content.decode()

    item.mark_returned(student)
    page = client.get(reverse("items:my_claims")).content.decode()
    assert "Silver keys" in page
    assert "Cancel my claim" not in page
