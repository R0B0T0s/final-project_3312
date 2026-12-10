import pytest

from items.models import Item, TransitionNotAllowed
from tests.helpers import make_item, make_user


def make_claimed_item(owner, claimant, **fields):
    item = make_item(owner, status=Item.Status.OPEN, **fields)
    item.claim(claimant, "It has my initials on it.")
    owner.notices.all().delete()  # Start each test with no notices from the claim itself.
    return item


@pytest.mark.django_db
@pytest.mark.parametrize("actor", ["claimant", "owner", "admin"])
def test_release_claim_reopens_the_item_for_permitted_users_only(
    student, other_student, admin_user, actor
):
    item = make_claimed_item(student, other_student)
    acting_user = {"claimant": other_student, "owner": student, "admin": admin_user}[actor]

    # A third party can't undo someone else's claim.
    with pytest.raises(TransitionNotAllowed):
        item.release_claim(make_user())
    item.refresh_from_db()
    assert item.status == Item.Status.CLAIMED

    item.release_claim(acting_user)

    item.refresh_from_db()
    assert item.status == Item.Status.OPEN
    assert item.claimed_by is None
    assert item.claimed_at is None
    assert item.claim_note == ""

    # Now it's Open again, so there is no claim left to release.
    with pytest.raises(TransitionNotAllowed):
        item.release_claim(acting_user)


@pytest.mark.django_db
@pytest.mark.parametrize(
    ("actor", "notified", "not_notified"),
    [
        ("claimant", "owner", "claimant"),  # Claimant cancels: the poster hears about it.
        ("owner", "claimant", "owner"),  # Poster releases: the claimant hears about it.
        ("admin", "claimant", "owner"),  # Admin releases: the claimant hears about it.
    ],
)
def test_release_claim_notifies_the_other_party(
    student, other_student, admin_user, actor, notified, not_notified
):
    item = make_claimed_item(student, other_student, title="Grey hoodie")
    people = {"owner": student, "claimant": other_student, "admin": admin_user}

    item.release_claim(people[actor])

    assert people[notified].notices.count() == 1
    notice = people[notified].notices.get()
    assert "Grey hoodie" in notice.message
    assert not people[not_notified].notices.exists()
    assert not admin_user.notices.exists()
