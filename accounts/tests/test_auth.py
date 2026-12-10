import pytest
from django.urls import reverse

from accounts.models import User
from tests.helpers import DEFAULT_PASSWORD, make_user

PASSWORD = "Sturdy-pass-9081"


@pytest.mark.django_db
def test_signup_rejects_duplicate_email_ignoring_case(client):
    make_user(email="taken@example.edu")

    response = client.post(
        reverse("accounts:signup"),
        {
            "username": "newbie",
            "email": "Taken@Example.edu",
            "password1": PASSWORD,
            "password2": PASSWORD,
        },
    )

    assert "email" in response.context["form"].errors
    assert not User.objects.filter(username="newbie").exists()


@pytest.mark.django_db
def test_signup_requires_email(client):
    response = client.post(
        reverse("accounts:signup"),
        {"username": "newbie", "email": "", "password1": PASSWORD, "password2": PASSWORD},
    )

    assert "email" in response.context["form"].errors


@pytest.mark.django_db
def test_signup_logs_the_new_user_in(client):
    client.post(
        reverse("accounts:signup"),
        {
            "username": "newbie",
            "email": "newbie@example.edu",
            "password1": PASSWORD,
            "password2": PASSWORD,
        },
    )

    response = client.get(reverse("home"))
    assert response.context["user"].username == "newbie"


@pytest.mark.django_db
def test_login_and_logout_with_username_and_password(client):
    make_user(username="sam")

    response = client.post(reverse("login"), {"username": "sam", "password": DEFAULT_PASSWORD})
    assert response.status_code == 302
    assert client.get(reverse("home")).context["user"].is_authenticated

    client.post(reverse("logout"))
    assert not client.get(reverse("home")).context["user"].is_authenticated


@pytest.mark.django_db
def test_login_with_wrong_password_fails(client):
    make_user(username="sam")

    response = client.post(reverse("login"), {"username": "sam", "password": "wrong"})

    assert response.status_code == 200
    assert not response.context["user"].is_authenticated


def test_sidebar_hides_member_links_from_anonymous_visitors(client, db):
    html = client.get(reverse("home")).content.decode()

    assert "Browse items" in html
    assert "My posts" not in html
    assert "My claims" not in html
    assert "Log in" in html


def test_sidebar_shows_member_links_when_logged_in(student_client, student):
    html = student_client.get(reverse("home")).content.decode()

    for label in ("Browse items", "Report an item", "My posts", "My claims", "Notices"):
        assert label in html
    assert student.username in html
    assert "Log out" in html


def test_admin_user_can_use_the_django_admin_site(admin_client):
    assert admin_client.get(reverse("admin:index")).status_code == 200


def test_student_cannot_use_the_django_admin_site(student_client):
    assert student_client.get(reverse("admin:index")).status_code == 302
