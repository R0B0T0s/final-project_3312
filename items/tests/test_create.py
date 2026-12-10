import pytest
from django.urls import reverse
from django.utils import timezone

from items.models import Item, Tag


def post_data(**overrides):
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


@pytest.mark.django_db
def test_creating_a_post_saves_it_pending_and_owned_by_the_poster(
    student_client, student, other_student
):
    # A forged status/owner in the request must be ignored.
    data = post_data(status=Item.Status.OPEN, owner=other_student.pk)

    response = student_client.post(reverse("items:create"), data)

    assert response.status_code == 302
    item = Item.objects.get(title="Blue umbrella")
    assert item.status == Item.Status.PENDING
    assert item.owner == student
    assert [t.name for t in item.tags.all()] == ["Other"]


@pytest.mark.django_db
def test_a_post_needs_at_least_one_tag(student_client):
    response = student_client.post(reverse("items:create"), post_data(tags=[]))

    assert response.status_code == 200
    assert "tags" in response.context["form"].errors
    assert not Item.objects.exists()


@pytest.mark.django_db
@pytest.mark.parametrize("field", ["type", "title", "description", "location", "date"])
def test_required_fields_are_enforced(student_client, field):
    response = student_client.post(reverse("items:create"), post_data(**{field: ""}))

    assert field in response.context["form"].errors
    assert not Item.objects.exists()


@pytest.mark.django_db
def test_location_details_and_photo_are_optional(student_client):
    response = student_client.post(reverse("items:create"), post_data(location_details=""))

    assert response.status_code == 302
    item = Item.objects.get()
    assert item.location_details == ""
    assert not item.photo


@pytest.mark.django_db
def test_a_post_can_have_several_tags(student_client):
    tag_ids = list(Tag.objects.filter(name__in=["Keys", "Wallet"]).values_list("pk", flat=True))

    student_client.post(reverse("items:create"), post_data(tags=tag_ids))

    assert set(Item.objects.get().tags.values_list("name", flat=True)) == {"Keys", "Wallet"}


@pytest.mark.django_db
def test_the_create_form_offers_the_fixed_tags_and_locations(student_client):
    response = student_client.get(reverse("items:create"))

    html = response.content.decode()
    for name in ["Electronics", "Bags", "Keys", "Clothing", "Wallet", "Other"]:
        assert name in html
    for _, label in Item.Location.choices:
        assert label in html
    assert 'type="date"' in html
    assert 'enctype="multipart/form-data"' in html


@pytest.mark.django_db
def test_creating_redirects_to_my_posts(student_client):
    response = student_client.post(reverse("items:create"), post_data())

    assert response.url == reverse("items:my_posts")


@pytest.mark.django_db
@pytest.mark.parametrize("method", ["get", "post"])
def test_anonymous_users_are_sent_to_log_in_when_posting(client, method):
    url = reverse("items:create")

    response = getattr(client, method)(url, post_data() if method == "post" else None)

    assert response.status_code == 302
    assert response.url.startswith(reverse("login"))
    assert "next=" in response.url
    assert not Item.objects.exists()


@pytest.mark.django_db
def test_type_offers_only_lost_and_found(student_client):
    form = student_client.get(reverse("items:create")).context["form"]

    assert [value for value, _ in form.fields["type"].choices] == ["LOST", "FOUND"]


def test_parking_location_is_labelled_parking_lot():
    assert Item.Location.PARKING.label == "Parking Lot"
