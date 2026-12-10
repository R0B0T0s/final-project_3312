import pytest
from django.urls import reverse

from items.models import Item
from tests.helpers import make_item


@pytest.mark.django_db
def test_my_posts_lists_only_my_posts_with_their_status(student_client, student, other_student):
    make_item(student, title="My pending wallet", status=Item.Status.PENDING)
    make_item(student, title="My open keys", status=Item.Status.OPEN)
    make_item(other_student, title="Someone else's laptop", status=Item.Status.PENDING)

    response = student_client.get(reverse("items:my_posts"))

    assert response.status_code == 200
    rows = {item.title: item.get_status_display() for item in response.context["items"]}
    assert rows == {"My pending wallet": "Pending", "My open keys": "Open"}
    html = response.content.decode()
    assert "My pending wallet" in html
    assert "Someone else&#x27;s laptop" not in html
    assert 'data-status="PENDING"' in html
    assert 'data-status="OPEN"' in html


@pytest.mark.django_db
def test_my_posts_requires_login(client):
    response = client.get(reverse("items:my_posts"))

    assert response.status_code == 302
    assert response.url.startswith(reverse("login"))


@pytest.mark.django_db
def test_my_posts_shows_an_empty_state(student_client):
    response = student_client.get(reverse("items:my_posts"))

    assert "You haven't posted anything yet" in response.content.decode()


@pytest.mark.django_db
def test_sidebar_links_to_report_and_my_posts_only_when_logged_in(client, student):
    anonymous = client.get(reverse("home")).content.decode()
    assert reverse("items:my_posts") not in anonymous

    client.force_login(student)
    html = client.get(reverse("home")).content.decode()
    assert f'href="{reverse("items:create")}"' in html
    assert f'href="{reverse("items:my_posts")}"' in html
