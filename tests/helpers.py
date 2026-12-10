"""Shared helpers for building test (and demo) data with sensible defaults."""

from datetime import timedelta
from io import BytesIO
from itertools import count

from django.core.files.uploadedfile import SimpleUploadedFile
from django.utils import timezone
from PIL import Image, ImageDraw, ImageFont

from accounts.models import User

DEFAULT_PASSWORD = "test-pass-123!"

_seq = count(1)


def make_user(
    role=User.Role.STUDENT,
    *,
    suspended_for=None,
    username=None,
    email=None,
    password=DEFAULT_PASSWORD,
    **extra,
):
    """Create a user with the given role.

    ``suspended_for`` is a timedelta: positive means suspended until that far in the
    future, negative means a suspension that has already expired.
    """
    n = next(_seq)
    username = username or f"{role.lower()}{n}"
    email = email or f"{username}@example.edu"
    if role == User.Role.ADMIN:
        user = User.objects.create_superuser(
            username=username, email=email, password=password, **extra
        )
    else:
        user = User.objects.create_user(
            username=username, email=email, password=password, role=role, **extra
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


def image_upload(fmt="PNG", *, size=None, name=None, color="blue", dimensions=(10, 10), label=""):
    """A real image file in ``fmt``, padded with trailing bytes to ``size`` if given.

    ``color``, ``dimensions`` and an optional centred ``label`` make nicer demo photos.
    """
    buffer = BytesIO()
    image = Image.new("RGB", dimensions, color)
    if label:
        draw = ImageDraw.Draw(image)
        font = ImageFont.load_default(size=max(12, dimensions[1] // 9))
        draw.text(
            (dimensions[0] / 2, dimensions[1] / 2), label, fill="white", font=font, anchor="mm"
        )
    image.save(buffer, format=fmt)
    content = buffer.getvalue()
    if size is not None:
        content += b"\0" * (size - len(content))
    return SimpleUploadedFile(name or f"photo.{fmt.lower()}", content)


def item_post_data(**overrides):
    """Valid POST data for the item form; override any field."""
    from items.models import Item, Tag

    data = {
        "type": Item.Type.FOUND,
        "title": "Blue umbrella",
        "description": "Compact blue umbrella with a wooden handle.",
        "location": Item.Location.LIBRARY,
        "location_details": "By the front desk",
        "date": timezone.localdate().isoformat(),
        "tags": [Tag.objects.get(name="Other").pk],
    }
    data.update(overrides)
    return data
