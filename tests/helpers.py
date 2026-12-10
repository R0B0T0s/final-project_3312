"""Shared helpers for building test (and demo) data with sensible defaults."""

from datetime import timedelta
from itertools import count

from django.utils import timezone

from accounts.models import User

DEFAULT_PASSWORD = "test-pass-123!"

_seq = count(1)


def make_user(role=User.Role.STUDENT, *, suspended_for=None, username=None, email=None, **extra):
    """Create a user with the given role.

    ``suspended_for`` is a timedelta: positive means suspended until that far in the
    future, negative means a suspension that has already expired.
    """
    n = next(_seq)
    username = username or f"{role.lower()}{n}"
    email = email or f"{username}@example.edu"
    if role == User.Role.ADMIN:
        user = User.objects.create_superuser(
            username=username, email=email, password=DEFAULT_PASSWORD, **extra
        )
    else:
        user = User.objects.create_user(
            username=username, email=email, password=DEFAULT_PASSWORD, role=role, **extra
        )
    if suspended_for is not None:
        user.suspended_until = timezone.now() + suspended_for
        user.save(update_fields=["suspended_until"])
    return user


def make_suspended_user(role=User.Role.STUDENT, days=7, **kwargs):
    return make_user(role, suspended_for=timedelta(days=days), **kwargs)


def make_item(owner, *, status=None, tags=("Other",), **fields):
    """Create an item owned by ``owner``. ``tags`` are names of existing (seeded) tags."""
    from items.models import Item, Tag

    n = next(_seq)
    values = {
        "type": Item.Type.FOUND,
        "title": f"Item {n}",
        "description": f"Description for item {n}.",
        "location": Item.Location.LIBRARY,
        "date": timezone.localdate(),
        "status": status or Item.Status.PENDING,
    }
    values.update(fields)
    item = Item.objects.create(owner=owner, **values)
    item.tags.set(Tag.objects.filter(name__in=tags))
    return item
