import pytest
from django.urls import reverse

from items.models import Item
from tests.helpers import make_item


@pytest.mark.django_db
def test_pending_posts_never_appear_publicly(client, student, other_student):
    pending = make_item(student, title="Secret pending scarf", status=Item.Status.PENDING)
    opened = make_item(student, title="Public open umbrella", status=Item.Status.OPEN)

    # Listing: the Open post is there, the Pending one is not (anonymous or logged in).
    for viewer in (None, other_student, student):
        if viewer:
            client.force_login(viewer)
        response = client.get(reverse("home"))
        assert response.status_code == 200
        titles = [item.title for item in response.context["items"]]
        assert "Public open umbrella" in titles
        assert "Secret pending scarf" not in titles
        assert "Secret pending scarf" not in response.content.decode()
        client.logout()

    # Detail: public posts open for anyone; a Pending post is a 404 for everyone but its owner.
    assert client.get(reverse("items:detail", args=[opened.pk])).status_code == 200
    assert client.get(reverse("items:detail", args=[pending.pk])).status_code == 404
    client.force_login(other_student)
    assert client.get(reverse("items:detail", args=[pending.pk])).status_code == 404
    client.force_login(student)
    assert client.get(reverse("items:detail", args=[pending.pk])).status_code == 200
