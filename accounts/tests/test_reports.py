from datetime import timedelta

import pytest
from django.core.exceptions import PermissionDenied, ValidationError
from django.utils import dateformat, timezone

from accounts.models import PERMANENT_SUSPENSION_UNTIL, AccountReport, SuspensionDuration, User
from tests.helpers import make_user


@pytest.mark.django_db
def test_filing_a_report_refuses_self_admin_and_duplicate_pending_targets(
    student, other_student, faculty, admin_user
):
    report = AccountReport.file(student, other_student, "Posting fake items.")
    assert report.status == AccountReport.Status.PENDING
    assert (report.reporter, report.reported) == (student, other_student)

    # Faculty accounts can be reported too.
    AccountReport.file(student, faculty, "Rude in claim notes.")

    with pytest.raises(ValidationError):
        AccountReport.file(student, student, "Reporting myself.")
    with pytest.raises(ValidationError):
        AccountReport.file(student, admin_user, "Reporting the admin.")
    with pytest.raises(ValidationError):
        AccountReport.file(student, other_student, "Second report, same person.")
    with pytest.raises(ValidationError):
        AccountReport.file(other_student, faculty, "   ")

    # Someone else may still report the same person.
    AccountReport.file(faculty, other_student, "Also saw the fake items.")
    assert AccountReport.objects.count() == 3

    # Once the first report is resolved, the same reporter may file a new one.
    report.status = AccountReport.Status.DISMISSED
    report.save()
    AccountReport.file(student, other_student, "They're doing it again.")
    assert AccountReport.objects.filter(reporter=student, reported=other_student).count() == 2


@pytest.mark.django_db
@pytest.mark.parametrize(
    "duration, length",
    [
        (SuspensionDuration.ONE_DAY, timedelta(days=1)),
        (SuspensionDuration.SEVEN_DAYS, timedelta(days=7)),
        (SuspensionDuration.THIRTY_DAYS, timedelta(days=30)),
        (SuspensionDuration.PERMANENT, None),
    ],
)
def test_suspend_sets_suspended_until_resolves_all_pending_reports_and_notifies(
    duration, length, student, other_student, faculty, admin_user
):
    first = AccountReport.file(student, other_student, "Fake items.")
    second = AccountReport.file(faculty, other_student, "Spam posts.")
    about_someone_else = AccountReport.file(other_student, faculty, "Unrelated.")

    before = timezone.now()
    other_student.suspend(admin_user, duration)
    after = timezone.now()

    other_student.refresh_from_db()
    assert other_student.suspended_until is not None
    if length is None:
        assert other_student.suspended_until == PERMANENT_SUSPENSION_UNTIL
    else:
        assert before + length <= other_student.suspended_until <= after + length
    assert other_student.is_suspended

    for report in (first, second):
        report.refresh_from_db()
        assert report.status == AccountReport.Status.SUSPENDED
        assert report.reviewed is not None
    about_someone_else.refresh_from_db()
    assert about_someone_else.status == AccountReport.Status.PENDING

    notice = other_student.notices.get()
    assert "suspended" in notice.message.lower()
    if length is None:
        assert "permanent" in notice.message.lower()
    else:
        until = timezone.localtime(other_student.suspended_until)
        assert dateformat.format(until, "M j, Y") in notice.message


@pytest.mark.django_db
def test_suspend_refuses_admin_targets_self_and_non_admins(
    student, other_student, faculty, admin_user
):
    second_admin = make_user(User.Role.ADMIN)
    AccountReport.file(student, other_student, "Fake items.")

    with pytest.raises(ValidationError):
        second_admin.suspend(admin_user, SuspensionDuration.ONE_DAY)
    with pytest.raises(ValidationError):
        admin_user.suspend(admin_user, SuspensionDuration.ONE_DAY)
    with pytest.raises(PermissionDenied):
        other_student.suspend(faculty, SuspensionDuration.ONE_DAY)

    other_student.refresh_from_db()
    second_admin.refresh_from_db()
    assert not other_student.is_suspended and not second_admin.is_suspended
    assert AccountReport.objects.get().status == AccountReport.Status.PENDING
    assert not other_student.notices.exists()


@pytest.mark.django_db
def test_dismiss_resolves_only_pending_reports_about_that_user(
    student, other_student, faculty, admin_user
):
    first = AccountReport.file(student, other_student, "Fake items.")
    second = AccountReport.file(faculty, other_student, "Spam posts.")
    already_suspended = AccountReport.file(admin_user, other_student, "Earlier report.")
    already_suspended.status = AccountReport.Status.SUSPENDED
    already_suspended.save()
    about_someone_else = AccountReport.file(other_student, faculty, "Unrelated.")
    other_student.suspended_until = timezone.now() + timedelta(days=3)
    other_student.save()
    suspended_until = other_student.suspended_until

    other_student.dismiss_reports(admin_user)

    for report in (first, second):
        report.refresh_from_db()
        assert report.status == AccountReport.Status.DISMISSED
        assert report.reviewed is not None
    already_suspended.refresh_from_db()
    assert already_suspended.status == AccountReport.Status.SUSPENDED
    about_someone_else.refresh_from_db()
    assert about_someone_else.status == AccountReport.Status.PENDING

    # Dismissing doesn't touch a running suspension or send a notice.
    other_student.refresh_from_db()
    assert other_student.suspended_until == suspended_until
    assert not other_student.notices.exists()


@pytest.mark.django_db
def test_only_an_admin_can_dismiss_reports(student, other_student, faculty):
    report = AccountReport.file(student, other_student, "Fake items.")

    with pytest.raises(PermissionDenied):
        other_student.dismiss_reports(faculty)

    report.refresh_from_db()
    assert report.status == AccountReport.Status.PENDING
