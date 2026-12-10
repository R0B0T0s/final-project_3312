import pytest
from django.urls import reverse
from django.utils import timezone

from accounts.models import InviteCode
from tests.helpers import make_user


@pytest.mark.django_db
def test_new_invite_codes_get_a_random_code_that_differs_each_time(admin_user):
    first = InviteCode.objects.create(created_by=admin_user)
    assert len(first.code) >= 8

    second = InviteCode.objects.create(created_by=admin_user)
    assert first.code != second.code


@pytest.mark.django_db
def test_admin_generates_a_code_and_the_list_shows_who_used_it(admin_client, admin_user):
    response = admin_client.post(reverse("admin:accounts_invitecode_add"), {})
    assert response.status_code == 302
    invite = InviteCode.objects.get()
    assert invite.created_by == admin_user

    student = make_user(username="newprof")
    invite.used_by, invite.used_at = student, timezone.now()
    invite.save()

    changelist = admin_client.get(reverse("admin:accounts_invitecode_changelist"))
    assert invite.code in changelist.content.decode()
    assert "newprof" in changelist.content.decode()
