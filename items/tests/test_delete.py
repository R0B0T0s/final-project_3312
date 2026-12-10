from pathlib import Path

import pytest
from django.urls import reverse

from items.models import Item
from tests.helpers import image_upload, make_item


def url(item):
    return reverse("items:delete", args=[item.pk])


@pytest.mark.django_db
def test_the_owner_or_an_admin_can_delete_and_others_are_refused(
    client, student, other_student, faculty, admin_user
):
    # The owner can delete their own post in any status.
    client.force_login(student)
    for status in Item.Status.values:
        item = make_item(student, status=status)
        assert client.post(url(item)).status_code == 302, status
        assert not Item.objects.filter(pk=item.pk).exists(), status

    # An Admin can delete anyone's post.
    client.force_login(admin_user)
    item = make_item(student, status=Item.Status.CLAIMED)
    assert client.post(url(item)).status_code == 302
    assert not Item.objects.filter(pk=item.pk).exists()

    # Another student, or a faculty member, is refused and the post stays.
    item = make_item(student, status=Item.Status.OPEN)
    for other in (other_student, faculty):
        client.force_login(other)
        assert client.post(url(item)).status_code == 403, other.role
        assert Item.objects.filter(pk=item.pk).exists(), other.role


@pytest.mark.django_db
def test_deleting_through_the_endpoint_removes_the_photo_file(media_root, student_client, student):
    item = make_item(student, status=Item.Status.OPEN, photo=image_upload("PNG"))
    path = Path(item.photo.path)
    assert path.exists()

    response = student_client.post(url(item))

    assert response.url == reverse("items:my_posts")
    assert not Item.objects.filter(pk=item.pk).exists()
    assert not path.exists()


@pytest.mark.django_db
def test_delete_requires_post(student_client, student):
    item = make_item(student)
    assert student_client.get(url(item)).status_code == 405
    assert Item.objects.filter(pk=item.pk).exists()
