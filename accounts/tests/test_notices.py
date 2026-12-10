import re

import pytest
from django.urls import reverse

from accounts.models import notify


def unread_badge(response):
    """The sidebar's unread-notice badge text, or None when no badge is shown."""
    match = re.search(r'id="unread-notice-count"[^>]*>\s*(\d+)\s*<', response.content.decode())
    return match and match.group(1)


@pytest.mark.django_db
def test_sidebar_shows_unread_count_and_viewing_notices_marks_them_read(
    client, student, other_student
):
    notify(student, "Your post “Blue umbrella” was rejected and removed. Reason: Duplicate")
    notify(student, "Second notice")
    notify(other_student, "Someone else's notice")
    client.force_login(student)

    assert unread_badge(client.get(reverse("home"))) == "2"

    page = client.get(reverse("accounts:notices"))
    body = page.content.decode()
    assert "Reason: Duplicate" in body and "Second notice" in body
    assert "Someone else's notice" not in body

    assert unread_badge(client.get(reverse("home"))) is None
    assert not student.notices.filter(read=False).exists()
    assert other_student.notices.filter(read=False).count() == 1


@pytest.mark.django_db
def test_notices_page_requires_login(client):
    response = client.get(reverse("accounts:notices"))
    assert response.status_code == 302
    assert reverse("login") in response.url
