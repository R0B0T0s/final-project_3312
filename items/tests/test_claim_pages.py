import pytest
from django.urls import reverse

from items.models import Item
from tests.helpers import make_item, make_user


def detail(client, item):
    return client.get(reverse("items:detail", args=[item.pk])).content.decode()


@pytest.mark.django_db
def test_claim_button_label_depends_on_item_type(student_client, other_student):
    found = make_item(other_student, type=Item.Type.FOUND, status=Item.Status.OPEN)
    lost = make_item(other_student, type=Item.Type.LOST, status=Item.Status.OPEN)

    found_page, lost_page = detail(student_client, found), detail(student_client, lost)

    assert ">Claim</button>" in found_page
    assert "I found this" not in found_page
    assert ">I found this</button>" in lost_page


@pytest.mark.django_db
def test_claim_form_hidden_from_owner_and_on_non_open_items(client, student, other_student):
    own = make_item(student, status=Item.Status.OPEN)
    claimed = make_item(other_student, status=Item.Status.OPEN)
    claimed.claim(make_user(), "Mine.")

    client.force_login(student)
    assert 'id="claim-form"' not in detail(client, own)
    claimed_page = detail(client, claimed)
    assert 'id="claim-form"' not in claimed_page
    assert "already claimed" in claimed_page


@pytest.mark.django_db
def test_anonymous_visitor_is_invited_to_log_in_to_claim(client, student):
    item = make_item(student, status=Item.Status.OPEN)

    page = detail(client, item)

    assert 'id="claim-form"' not in page
    assert f"{reverse('login')}?next=" in page


@pytest.mark.django_db
def test_suspended_user_can_still_claim(suspended_client, suspended_student, student):
    item = make_item(student, status=Item.Status.OPEN)

    response = suspended_client.post(reverse("items:claim", args=[item.pk]), {"note": "Mine."})

    assert response.status_code == 302
    item.refresh_from_db()
    assert item.status == Item.Status.CLAIMED
    assert item.claimed_by == suspended_student


@pytest.mark.django_db
def test_claimed_post_shows_action_needed_badge_in_my_posts(student_client, student, other_student):
    item = make_item(student, status=Item.Status.OPEN)
    item.claim(other_student, "Mine.")

    html = student_client.get(reverse("items:my_posts")).content.decode()

    assert "Claimed, action needed" in html


@pytest.mark.django_db
def test_my_claims_lists_only_my_claims_with_poster_email(
    student_client, student, other_student, faculty
):
    mine = make_item(other_student, title="Claimed by me", status=Item.Status.OPEN)
    mine.claim(student, "Mine.")
    theirs = make_item(other_student, title="Claimed by faculty", status=Item.Status.OPEN)
    theirs.claim(faculty, "Mine.")
    make_item(other_student, title="Still open", status=Item.Status.OPEN)

    response = student_client.get(reverse("items:my_claims"))

    assert response.status_code == 200
    assert [item.title for item in response.context["items"]] == ["Claimed by me"]
    assert other_student.email in response.content.decode()


@pytest.mark.django_db
def test_my_claims_requires_login_and_is_linked_in_the_sidebar(client, student_client):
    page = student_client.get(reverse("home")).content.decode()
    assert f'href="{reverse("items:my_claims")}"' in page

    student_client.logout()
    response = client.get(reverse("items:my_claims"))
    assert response.status_code == 302
    assert response.url.startswith(reverse("login"))


@pytest.mark.django_db
def test_public_cards_show_claimed_status(client, student, other_student):
    item = make_item(student, title="Red scarf", status=Item.Status.OPEN)
    item.claim(other_student, "Mine.")

    html = client.get(reverse("home")).content.decode()

    assert "Red scarf" in html
    assert 'data-status="CLAIMED"' in html
