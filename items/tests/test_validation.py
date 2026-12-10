from datetime import timedelta

import pytest
from django.core.files.uploadedfile import SimpleUploadedFile
from django.utils import timezone

from items.forms import ItemForm
from items.validators import MAX_PHOTO_BYTES
from tests.helpers import image_upload
from tests.helpers import item_post_data as form_data


def days_ago(n):
    return (timezone.localdate() - timedelta(days=n)).isoformat()


@pytest.mark.django_db
@pytest.mark.parametrize(
    "date, valid",
    [
        (days_ago(0), True),  # today
        (days_ago(365), True),  # oldest allowed
        (days_ago(-1), False),  # tomorrow
        (days_ago(366), False),  # one day too old
        ("2026-02-30", False),  # impossible date
    ],
)
def test_date_must_be_within_the_last_365_days(date, valid):
    form = ItemForm(data=form_data(date=date))

    assert form.is_valid() == valid, form.errors
    if not valid:
        assert "date" in form.errors


@pytest.mark.django_db
@pytest.mark.parametrize("fmt", ["JPEG", "PNG", "GIF", "WEBP"])
def test_allowed_image_types_up_to_5_mb_are_accepted(fmt):
    form = ItemForm(data=form_data(), files={"photo": image_upload(fmt, size=MAX_PHOTO_BYTES)})

    assert form.is_valid(), form.errors


@pytest.mark.django_db
@pytest.mark.parametrize(
    "upload",
    [
        pytest.param(lambda: image_upload("PNG", size=MAX_PHOTO_BYTES + 1), id="over-5-mb"),
        pytest.param(lambda: image_upload("BMP"), id="disallowed-image-type"),
        pytest.param(
            lambda: SimpleUploadedFile("notes.jpg", b"not an image at all"), id="not-an-image"
        ),
    ],
)
def test_oversized_or_non_allowed_photos_are_rejected(upload):
    form = ItemForm(data=form_data(), files={"photo": upload()})

    assert not form.is_valid()
    assert "photo" in form.errors


@pytest.mark.django_db
def test_the_date_picker_is_limited_to_the_allowed_range():
    widget_html = str(ItemForm()["date"])

    assert 'type="date"' in widget_html
    assert f'min="{days_ago(365)}"' in widget_html
    assert f'max="{days_ago(0)}"' in widget_html
