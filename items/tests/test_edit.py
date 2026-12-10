import pytest
from django.urls import reverse

from items.models import Item, Tag
from tests.helpers import item_post_data, make_item


@pytest.mark.django_db
def test_only_the_owner_can_edit_and_only_while_pending_or_open(student, other_student, admin_user):
    for status in (Item.Status.PENDING, Item.Status.OPEN):
        item = make_item(student, status=status)
        assert item.can_edit(student), status
        assert not item.can_edit(other_student), status
        assert not item.can_edit(admin_user), status

    for status in (Item.Status.CLAIMED, Item.Status.RETURNED):
        item = make_item(student, status=status)
        assert not item.can_edit(student), status


@pytest.mark.django_db
def test_saving_an_edit_to_an_open_post_sends_it_back_to_pending(student_client, student):
    item = make_item(student, status=Item.Status.OPEN, title="Old title")

    response = student_client.post(
        reverse("items:edit", args=[item.pk]), item_post_data(title="New title")
    )

    assert response.status_code == 302
    item.refresh_from_db()
    assert item.title == "New title"
    assert item.status == Item.Status.PENDING


@pytest.mark.django_db
def test_editing_a_pending_post_keeps_it_pending_and_updates_tags(student_client, student):
    item = make_item(student, status=Item.Status.PENDING, tags=("Other",))
    keys = Tag.objects.get(name="Keys")

    response = student_client.post(
        reverse("items:edit", args=[item.pk]), item_post_data(tags=[keys.pk])
    )

    assert response.status_code == 302
    item.refresh_from_db()
    assert item.status == Item.Status.PENDING
    assert list(item.tags.all()) == [keys]


@pytest.mark.django_db
def test_edit_page_is_refused_for_locked_posts_and_other_users(client, student, other_student):
    client.force_login(student)
    for status in (Item.Status.CLAIMED, Item.Status.RETURNED):
        item = make_item(student, status=status, title="Locked")
        assert client.get(reverse("items:edit", args=[item.pk])).status_code == 403
        response = client.post(reverse("items:edit", args=[item.pk]), item_post_data())
        assert response.status_code == 403
        item.refresh_from_db()
        assert (item.title, item.status) == ("Locked", status)

    client.force_login(other_student)
    item = make_item(student, status=Item.Status.OPEN)
    assert client.get(reverse("items:edit", args=[item.pk])).status_code == 403


@pytest.mark.django_db
def test_anonymous_edit_and_delete_go_to_login(client, student):
    item = make_item(student, status=Item.Status.OPEN)
    for name in ("items:edit", "items:delete"):
        response = client.post(reverse(name, args=[item.pk]))
        assert response.status_code == 302
        assert response.url.startswith(reverse("login"))
    assert Item.objects.filter(pk=item.pk).exists()


@pytest.mark.django_db
def test_edit_and_delete_buttons_appear_only_when_allowed(client, student, other_student):
    item = make_item(student, status=Item.Status.OPEN)
    edit_url = reverse("items:edit", args=[item.pk])
    delete_url = reverse("items:delete", args=[item.pk])
    detail = reverse("items:detail", args=[item.pk])

    client.force_login(student)
    page = client.get(detail).content.decode()
    assert edit_url in page and delete_url in page

    client.force_login(other_student)
    page = client.get(detail).content.decode()
    assert edit_url not in page and delete_url not in page

    # Locked posts lose the Edit button but the owner can still delete.
    item.status = Item.Status.CLAIMED
    item.save()
    client.force_login(student)
    page = client.get(detail).content.decode()
    assert edit_url not in page and delete_url in page
