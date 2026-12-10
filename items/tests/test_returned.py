import pytest

from items.models import Item, TransitionNotAllowed
from tests.helpers import make_item, make_user


@pytest.mark.django_db
@pytest.mark.parametrize("actor", ["owner", "admin"])
def test_mark_returned_only_for_owner_or_admin_on_claimed_items(
    student, other_student, admin_user, actor
):
    # Only a Claimed item can be marked Returned.
    for status in (Item.Status.PENDING, Item.Status.OPEN):
        unclaimed = make_item(student, status=status)
        with pytest.raises(TransitionNotAllowed):
            unclaimed.mark_returned(student)
        unclaimed.refresh_from_db()
        assert unclaimed.status == status

    item = make_item(student, status=Item.Status.OPEN)
    item.claim(other_student, "That's my calculator.")

    # The claimant and third parties can't mark it Returned.
    for refused in (other_student, make_user()):
        with pytest.raises(TransitionNotAllowed):
            item.mark_returned(refused)
        item.refresh_from_db()
        assert item.status == Item.Status.CLAIMED

    item.mark_returned({"owner": student, "admin": admin_user}[actor])

    item.refresh_from_db()
    assert item.status == Item.Status.RETURNED
    # The record of who got it back is kept.
    assert item.claimed_by == other_student

    # Already Returned: can't be marked again.
    with pytest.raises(TransitionNotAllowed):
        item.mark_returned(student)
