from pathlib import Path

import pytest
from django.urls import reverse

from items.models import Item
from items.validators import MAX_PHOTO_BYTES
from tests.helpers import image_upload, item_post_data, make_item


@pytest.mark.django_db
def test_replacing_a_photo_deletes_the_old_file(media_root, student):
    item = make_item(student, photo=image_upload("PNG", name="old.png"))
    old_path = Path(item.photo.path)
    assert old_path.exists()

    item.photo = image_upload("JPEG", name="new.jpg")
    item.save()

    assert not old_path.exists()
    assert Path(item.photo.path).exists()
    assert Path(item.photo.path).is_relative_to(media_root)


@pytest.mark.django_db
def test_saving_without_changing_the_photo_keeps_the_file(media_root, student):
    item = make_item(student, photo=image_upload("PNG"))
    path = Path(item.photo.path)

    item.title = "Renamed"
    item.save()

    assert path.exists()


@pytest.mark.django_db
def test_clearing_a_photo_deletes_the_file(media_root, student):
    item = make_item(student, photo=image_upload("PNG"))
    path = Path(item.photo.path)

    item.photo = None
    item.save()

    assert not path.exists()


@pytest.mark.django_db
def test_photos_are_stored_under_a_year_month_folder(media_root, student):
    item = make_item(student, photo=image_upload("PNG"))

    assert item.photo.name.startswith(f"items/{item.created:%Y/%m}/")


@pytest.mark.django_db
def test_an_oversized_photo_shows_an_error_on_the_create_page(media_root, student_client):
    response = student_client.post(
        reverse("items:create"),
        item_post_data(photo=image_upload("PNG", size=MAX_PHOTO_BYTES + 1)),
    )

    assert response.status_code == 200
    assert "5 MB or smaller" in response.content.decode()
    assert not Item.objects.exists()
