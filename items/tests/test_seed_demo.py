import pytest
from django.core.management import call_command

from accounts.models import User
from items.models import Item


@pytest.mark.django_db
def test_seed_demo_creates_every_role_and_every_status(media_root):
    call_command("seed_demo")

    roles = set(User.objects.values_list("role", flat=True))
    assert roles == {User.Role.STUDENT, User.Role.FACULTY, User.Role.ADMIN}
    assert any(u.is_suspended for u in User.objects.all())

    statuses = set(Item.objects.values_list("status", flat=True))
    assert statuses == set(Item.Status.values)
    assert set(Item.objects.values_list("type", flat=True)) == set(Item.Type.values)
    assert Item.objects.values("location").distinct().count() >= 4
    assert Item.objects.values("tags").distinct().count() >= 4


@pytest.mark.django_db
def test_running_seed_demo_twice_does_not_crash_or_duplicate(media_root):
    call_command("seed_demo")
    counts = (User.objects.count(), Item.objects.count())

    call_command("seed_demo")

    assert (User.objects.count(), Item.objects.count()) == counts
