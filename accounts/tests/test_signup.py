import pytest
from django.urls import reverse

from accounts.models import User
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
