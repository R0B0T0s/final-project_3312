from datetime import timedelta

import pytest
from django.core.management import call_command
from django.utils import timezone

from accounts.models import User
from tests.helpers import make_user


@pytest.mark.django_db
@pytest.mark.parametrize(
    "offset, expected",
    [
        (None, False),  # never suspended
        (timedelta(minutes=-1), False),  # suspension already expired
        (timedelta(days=7), True),  # timed suspension still running
        (timedelta(days=365 * 100), True),  # "permanent" = far-future datetime
    ],
)
def test_is_suspended_only_when_suspended_until_is_in_the_future(offset, expected):
    user = make_user()
    user.suspended_until = None if offset is None else timezone.now() + offset

    assert user.is_suspended is expected


@pytest.mark.django_db
def test_createsuperuser_command_creates_an_admin(monkeypatch):
    monkeypatch.setenv("DJANGO_SUPERUSER_PASSWORD", "admin-pass-123!")

    call_command("createsuperuser", "--noinput", username="boss", email="boss@example.edu")

    admin = User.objects.get(username="boss")
    assert admin.role == User.Role.ADMIN
    assert admin.is_staff
    assert admin.is_superuser
    assert admin.check_password("admin-pass-123!")
