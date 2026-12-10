import pytest
from django.urls import reverse

from accounts.models import InviteCode, User
from tests.helpers import make_user

PASSWORD = "Sturdy-pass-9081"


def signup_data(username, email):
    return {"username": username, "email": email, "password1": PASSWORD, "password2": PASSWORD}


@pytest.mark.django_db
def test_signup_creates_a_student_and_rejects_a_duplicate_email(client):
    make_user(username="first", email="taken@example.edu")
    url = reverse("accounts:signup")

    duplicate = client.post(url, signup_data("second", "taken@example.edu"))

    assert duplicate.status_code == 200
    assert "email" in duplicate.context["form"].errors
    assert not User.objects.filter(username="second").exists()

    fresh = client.post(url, signup_data("second", "second@example.edu"))

    assert fresh.status_code == 302
    user = User.objects.get(username="second")
    assert user.email == "second@example.edu"
    assert user.role == User.Role.STUDENT


@pytest.mark.django_db
def test_signup_with_a_valid_invite_code_creates_faculty_and_marks_the_code_used(
    client, admin_user
):
    invite = InviteCode.objects.create(created_by=admin_user)
    data = signup_data("prof", "prof@example.edu") | {"invite_code": invite.code}

    response = client.post(reverse("accounts:signup"), data)

    assert response.status_code == 302
    user = User.objects.get(username="prof")
    assert user.role == User.Role.FACULTY
    invite.refresh_from_db()
    assert invite.used_by == user
    assert invite.used_at is not None


@pytest.mark.django_db
@pytest.mark.parametrize("used", [False, True], ids=["invalid", "already-used"])
def test_signup_with_an_invalid_or_used_invite_code_shows_an_error_and_creates_no_account(
    client, admin_user, used
):
    if used:
        invite = InviteCode.objects.create(created_by=admin_user)
        signup_data_first = signup_data("firstprof", "firstprof@example.edu")
        client.post(reverse("accounts:signup"), signup_data_first | {"invite_code": invite.code})
        client.logout()
        code = invite.code
    else:
        code = "not-a-real-code"

    response = client.post(
        reverse("accounts:signup"),
        signup_data("latecomer", "latecomer@example.edu") | {"invite_code": code},
    )

    assert response.status_code == 200
    assert "invite_code" in response.context["form"].errors
    assert not User.objects.filter(username="latecomer").exists()
