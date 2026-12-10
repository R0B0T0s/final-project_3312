import pytest

from items.models import Tag


@pytest.mark.django_db
def test_the_six_initial_tags_exist_in_a_fresh_database():
    names = set(Tag.objects.values_list("name", flat=True))

    assert names == {"Electronics", "Bags", "Keys", "Clothing", "Wallet", "Other"}
