import pytest
from django.urls import reverse

from items.models import Item
from tests.helpers import image_upload, make_item


@pytest.mark.django_db
def test_listing_cards_show_type_title_location_date_tags_status_and_link(client, student):
    item = make_item(
        student,
        type=Item.Type.LOST,
        title="Grey hoodie",
        location=Item.Location.GYM,
        location_details="Bleachers",
        status=Item.Status.CLAIMED,
        tags=("Clothing",),
    )

    html = client.get(reverse("home")).content.decode()

    assert "Grey hoodie" in html
    assert "LOST" in html
    assert "Gym · Bleachers" in html
    assert item.date.strftime("%b") in html
    assert "Clothing" in html
    assert 'data-status="CLAIMED"' in html
    assert f'href="{reverse("items:detail", args=[item.pk])}"' in html
    assert "No photo" in html


@pytest.mark.django_db
def test_listing_shows_an_empty_state(client):
    assert "No items have been posted yet" in client.get(reverse("home")).content.decode()


@pytest.mark.django_db
def test_detail_page_shows_the_full_post(client, student, media_root):
    item = make_item(
        student,
        description="Dented corner, sticker of a fox.",
        status=Item.Status.OPEN,
        photo=image_upload(),
    )

    html = client.get(reverse("items:detail", args=[item.pk])).content.decode()

    assert "Dented corner, sticker of a fox." in html
    assert f'src="{item.photo.url}"' in html


@pytest.mark.django_db
def test_my_posts_links_to_each_detail_page(student_client, student):
    item = make_item(student)
    html = student_client.get(reverse("items:my_posts")).content.decode()
    assert f'href="{reverse("items:detail", args=[item.pk])}"' in html
