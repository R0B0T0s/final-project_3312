import re

import pytest
from django.urls import reverse

from accounts.models import AccountReport, User
from items.models import Item
from tests.helpers import make_item, make_user


def report_url(user):
    return reverse("accounts:report_user", args=[user.pk])


def suspend_url(user):
    return reverse("accounts:suspend_user", args=[user.pk])


def dismiss_url(user):
    return reverse("accounts:dismiss_reports", args=[user.pk])


QUEUE_URL = reverse("accounts:report_queue")


# --- Filing a report -------------------------------------------------------------------------


@pytest.mark.django_db
def test_report_form_files_a_report_and_returns_to_next(student_client, student, other_student):
    item_page = reverse("items:detail", args=[1])
    assert student_client.get(report_url(other_student)).status_code == 200

    response = student_client.post(
        report_url(other_student), {"reason": "Posting fake items.", "next": item_page}
    )

    assert response.status_code == 302
    assert response.url == item_page
    report = AccountReport.objects.get()
    assert (report.reporter, report.reported, report.reason) == (
        student,
        other_student,
        "Posting fake items.",
    )


@pytest.mark.django_db
def test_report_form_ignores_off_site_next(student_client, other_student):
    response = student_client.post(
        report_url(other_student), {"reason": "Spam", "next": "https://evil.example/"}
    )
    assert response.url == reverse("home")


@pytest.mark.django_db
def test_report_form_shows_errors_for_blank_reason_and_duplicate(student_client, other_student):
    response = student_client.post(report_url(other_student), {"reason": ""})
    assert response.status_code == 200
    assert "This field is required" in response.content.decode()

    student_client.post(report_url(other_student), {"reason": "Spam"})
    response = student_client.post(report_url(other_student), {"reason": "More spam"})
    assert response.status_code == 200
    assert "already have a pending report" in response.content.decode()
    assert AccountReport.objects.count() == 1


@pytest.mark.django_db
def test_reporting_yourself_or_an_admin_is_refused(student_client, student, admin_user):
    for target in (student, admin_user):
        assert student_client.get(report_url(target)).status_code == 403
        assert student_client.post(report_url(target), {"reason": "x"}).status_code == 403
    assert not AccountReport.objects.exists()


@pytest.mark.django_db
def test_reporting_requires_login(client, other_student):
    response = client.post(report_url(other_student), {"reason": "Spam"})
    assert response.status_code == 302
    assert reverse("login") in response.url
    assert not AccountReport.objects.exists()


@pytest.mark.django_db
def test_detail_page_report_links(client, student, other_student, admin_user):
    item = make_item(
        student, status=Item.Status.CLAIMED, claimed_by=other_student, claim_note="Mine"
    )
    admin_item = make_item(admin_user, status=Item.Status.OPEN)
    detail = reverse("items:detail", args=[item.pk])

    # Anonymous visitors and the poster see no link to report the poster.
    assert report_url(student) not in client.get(detail).content.decode()
    client.force_login(student)
    body = client.get(detail).content.decode()
    assert report_url(student) not in body
    # ...but the poster can report the claimant from the contact box.
    assert report_url(other_student) in body

    # Another user can report the poster, but nobody gets a link to report an Admin.
    client.force_login(other_student)
    assert report_url(student) in client.get(detail).content.decode()
    admin_detail = client.get(reverse("items:detail", args=[admin_item.pk])).content.decode()
    assert report_url(admin_user) not in admin_detail


# --- Admin report queue ------------------------------------------------------------------------


@pytest.mark.django_db
def test_only_the_admin_can_reach_the_queue_and_actions(client, student, faculty, other_student):
    AccountReport.file(student, other_student, "Spam")
    for user in (student, faculty):
        client.force_login(user)
        assert client.get(QUEUE_URL).status_code == 403
        assert client.post(suspend_url(other_student), {"duration": "1d"}).status_code == 403
        assert client.post(dismiss_url(other_student)).status_code == 403
    client.logout()
    assert client.get(QUEUE_URL).status_code == 302

    other_student.refresh_from_db()
    assert not other_student.is_suspended
    assert AccountReport.objects.get().status == AccountReport.Status.PENDING


@pytest.mark.django_db
def test_queue_shows_one_card_per_reported_user_with_every_report(
    admin_client, student, faculty, other_student
):
    AccountReport.file(student, other_student, "Fake items.")
    AccountReport.file(faculty, other_student, "Spam posts.")
    AccountReport.file(other_student, faculty, "Rude claim note.")
    resolved = AccountReport.file(student, faculty, "Old report.")
    resolved.status = AccountReport.Status.DISMISSED
    resolved.save()

    body = admin_client.get(QUEUE_URL).content.decode()

    assert body.count('class="card shadow-sm border-0 mb-3 report-card"') == 2
    assert f'id="report-card-{other_student.pk}"' in body
    assert f'id="report-card-{faculty.pk}"' in body
    assert "Fake items." in body and "Spam posts." in body and "Rude claim note." in body
    assert "Old report." not in body


@pytest.mark.django_db
def test_htmx_suspend_removes_the_card_and_updates_the_sidebar_count(
    admin_client, student, faculty, other_student
):
    AccountReport.file(student, other_student, "Fake items.")
    AccountReport.file(faculty, other_student, "Spam posts.")
    AccountReport.file(other_student, faculty, "Rude claim note.")

    response = admin_client.post(
        suspend_url(other_student), {"duration": "7d"}, HTTP_HX_REQUEST="true"
    )

    assert response.status_code == 200
    body = response.content.decode()
    assert f'id="report-card-{other_student.pk}"' not in body
    assert 'id="pending-report-count"' in body and 'hx-swap-oob="true"' in body
    assert ">1<" in body
    other_student.refresh_from_db()
    assert other_student.is_suspended
    assert not other_student.reports_received.filter(status=AccountReport.Status.PENDING).exists()
    assert other_student.notices.count() == 1


@pytest.mark.django_db
def test_plain_post_suspend_and_dismiss_redirect_to_the_queue(
    admin_client, student, faculty, other_student
):
    AccountReport.file(student, other_student, "Fake items.")
    AccountReport.file(student, faculty, "Spam.")

    response = admin_client.post(suspend_url(other_student), {"duration": "permanent"})
    assert response.status_code == 302 and response.url == QUEUE_URL
    other_student.refresh_from_db()
    assert other_student.suspended_until.year == 9999

    response = admin_client.post(dismiss_url(faculty))
    assert response.status_code == 302 and response.url == QUEUE_URL
    faculty.refresh_from_db()
    assert not faculty.is_suspended
    assert faculty.reports_received.get().status == AccountReport.Status.DISMISSED


@pytest.mark.django_db
def test_htmx_dismiss_removes_the_card(admin_client, student, other_student):
    AccountReport.file(student, other_student, "Spam")

    response = admin_client.post(dismiss_url(other_student), HTTP_HX_REQUEST="true")

    body = response.content.decode()
    assert f'id="report-card-{other_student.pk}"' not in body
    assert re.search(r'id="pending-report-count"[^>]*>0<', body)


@pytest.mark.django_db
def test_suspend_without_a_duration_shows_an_error_and_changes_nothing(
    admin_client, student, other_student
):
    AccountReport.file(student, other_student, "Spam")

    response = admin_client.post(
        suspend_url(other_student), {"duration": ""}, HTTP_HX_REQUEST="true"
    )
    body = response.content.decode()
    assert f'id="report-card-{other_student.pk}"' in body
    assert "Choose a suspension length" in body

    response = admin_client.post(suspend_url(other_student), {"duration": "forever"}, follow=True)
    assert "was not suspended" in response.content.decode()

    other_student.refresh_from_db()
    assert not other_student.is_suspended
    assert AccountReport.objects.get().status == AccountReport.Status.PENDING


@pytest.mark.django_db
def test_suspending_an_admin_through_the_endpoint_is_refused(admin_client):
    other_admin = make_user(User.Role.ADMIN)
    response = admin_client.post(suspend_url(other_admin), {"duration": "1d"})
    assert response.status_code == 403
    other_admin.refresh_from_db()
    assert not other_admin.is_suspended


@pytest.mark.django_db
def test_reports_against_an_already_suspended_user_are_still_queued(
    admin_client, student, suspended_student
):
    AccountReport.file(student, suspended_student, "Still causing trouble.")

    body = admin_client.get(QUEUE_URL).content.decode()

    assert f'id="report-card-{suspended_student.pk}"' in body
    assert "Suspended until" in body


@pytest.mark.django_db
def test_report_queue_actions_refuse_get(admin_client, other_student):
    assert admin_client.get(suspend_url(other_student)).status_code == 405
    assert admin_client.get(dismiss_url(other_student)).status_code == 405


@pytest.mark.django_db
def test_account_reports_sidebar_link_only_for_the_admin(client, student, faculty, admin_user):
    for user, visible in ((student, False), (faculty, False), (admin_user, True)):
        client.force_login(user)
        body = client.get(reverse("home")).content.decode()
        assert (QUEUE_URL in body) is visible
        assert ('id="pending-report-count"' in body) is visible
