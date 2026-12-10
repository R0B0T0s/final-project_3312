import secrets
from datetime import UTC, datetime, timedelta

from django.contrib.auth.models import AbstractUser, UserManager
from django.core.exceptions import PermissionDenied, ValidationError
from django.db import models, transaction
from django.utils import dateformat, timezone


class CustomUserManager(UserManager):
    """createsuperuser (and create_superuser) always produce an Admin-role user."""

    def create_superuser(self, username, email=None, password=None, **extra_fields):
        extra_fields.setdefault("role", User.Role.ADMIN)
        return super().create_superuser(username, email, password, **extra_fields)

    def currently_suspended(self):
        """Users whose suspension hasn't run out yet, ending soonest first."""
        return self.filter(suspended_until__gt=timezone.now()).order_by("suspended_until", "pk")


class User(AbstractUser):
    class Role(models.TextChoices):
        STUDENT = "STUDENT", "Student"
        FACULTY = "FACULTY", "Faculty"
        ADMIN = "ADMIN", "Admin"

    role = models.CharField(max_length=10, choices=Role.choices, default=Role.STUDENT)
    email = models.EmailField("email address", unique=True)
    suspended_until = models.DateTimeField(null=True, blank=True)

    objects = CustomUserManager()

    REQUIRED_FIELDS = ["email"]

    @property
    def is_suspended(self):
        return self.suspended_until is not None and self.suspended_until > timezone.now()

    @property
    def is_permanently_suspended(self):
        return self.suspended_until == PERMANENT_SUSPENSION_UNTIL

    @property
    def is_faculty_or_above(self):
        return self.role in (self.Role.FACULTY, self.Role.ADMIN)

    @property
    def is_admin_role(self):
        return self.role == self.Role.ADMIN

    def can_be_reported_by(self, user):
        """Logged-in, unsuspended users may report Students and Faculty other than themselves."""
        return (
            user.is_authenticated
            and not user.is_suspended
            and user.pk != self.pk
            and not self.is_admin_role
        )

    def suspend(self, admin, duration):
        """An Admin suspends this user for ``duration`` (a SuspensionDuration).

        Every pending report about the user is marked Suspended, and the user gets a notice.
        A new suspension replaces any running one, counted from now.
        """
        if not admin.is_admin_role:
            raise PermissionDenied("Only an admin can suspend accounts.")
        AccountReport.check_target(admin, self)
        if duration == SuspensionDuration.PERMANENT:
            self.suspended_until = PERMANENT_SUSPENSION_UNTIL
            until_text = "permanently"
        else:
            self.suspended_until = timezone.now() + SUSPENSION_LENGTHS[duration]
            until = timezone.localtime(self.suspended_until)
            until_text = f"until {dateformat.format(until, 'M j, Y, g:i a')}"
        with transaction.atomic():
            self.save(update_fields=["suspended_until"])
            self._resolve_pending_reports(AccountReport.Status.SUSPENDED)
            notify(
                self,
                f"Your account has been suspended {until_text}. While suspended you can't "
                "create or edit posts or report accounts.",
            )

    def dismiss_reports(self, admin):
        """An Admin dismisses every pending report about this user (any suspension stays)."""
        if not admin.is_admin_role:
            raise PermissionDenied("Only an admin can dismiss reports.")
        self._resolve_pending_reports(AccountReport.Status.DISMISSED)

    def lift_suspension(self, admin):
        """An Admin ends this user's suspension early (any pending reports stay queued)."""
        if not admin.is_admin_role:
            raise PermissionDenied("Only an admin can lift a suspension.")
        self.suspended_until = None
        self.save(update_fields=["suspended_until"])

    def _resolve_pending_reports(self, outcome):
        self.reports_received.filter(status=AccountReport.Status.PENDING).update(
            status=outcome, reviewed=timezone.now()
        )


class SuspensionDuration(models.TextChoices):
    ONE_DAY = "1d", "1 day"
    SEVEN_DAYS = "7d", "7 days"
    THIRTY_DAYS = "30d", "30 days"
    PERMANENT = "permanent", "Permanent"


# A permanent suspension is a far-future date, so `is_suspended` stays one comparison.
PERMANENT_SUSPENSION_UNTIL = datetime(9999, 1, 1, tzinfo=UTC)

SUSPENSION_LENGTHS = {
    SuspensionDuration.ONE_DAY: timedelta(days=1),
    SuspensionDuration.SEVEN_DAYS: timedelta(days=7),
    SuspensionDuration.THIRTY_DAYS: timedelta(days=30),
}


def generate_invite_code():
    return secrets.token_urlsafe(9)


class InviteCode(models.Model):
    """One-time code that turns a signup into a Faculty account."""

    code = models.CharField(max_length=32, unique=True, default=generate_invite_code)
    created_by = models.ForeignKey(
        User, on_delete=models.SET_NULL, null=True, blank=True, related_name="invite_codes_created"
    )
    created_at = models.DateTimeField(auto_now_add=True)
    used_by = models.OneToOneField(
        User, on_delete=models.SET_NULL, null=True, blank=True, related_name="invite_code_used"
    )
    used_at = models.DateTimeField(null=True, blank=True)

    def __str__(self):
        return self.code

    @property
    def is_used(self):
        return self.used_by_id is not None or self.used_at is not None


class Notice(models.Model):
    """A simple in-app message for a user, e.g. "your post was rejected"."""

    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name="notices")
    message = models.TextField()
    created = models.DateTimeField(auto_now_add=True)
    read = models.BooleanField(default=False)

    class Meta:
        ordering = ["-created", "-pk"]

    def __str__(self):
        return f"To {self.user}: {self.message[:50]}"


def notify(user, message):
    """Create an unread notice for ``user``."""
    return Notice.objects.create(user=user, message=message)


class AccountReport(models.Model):
    """A user's report about another (Student or Faculty) account, reviewed by the Admin."""

    class Status(models.TextChoices):
        PENDING = "PENDING", "Pending"
        SUSPENDED = "SUSPENDED", "Suspended"
        DISMISSED = "DISMISSED", "Dismissed"

    reporter = models.ForeignKey(User, on_delete=models.CASCADE, related_name="reports_filed")
    reported = models.ForeignKey(User, on_delete=models.CASCADE, related_name="reports_received")
    reason = models.TextField(max_length=500)
    status = models.CharField(max_length=10, choices=Status.choices, default=Status.PENDING)
    created = models.DateTimeField(auto_now_add=True)
    reviewed = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["created", "pk"]

    def __str__(self):
        return f"{self.reporter} reported {self.reported} ({self.get_status_display()})"

    @classmethod
    def file(cls, reporter, reported, reason):
        """File a Pending report, refusing self, Admin and duplicate pending reports."""
        reason = (reason or "").strip()
        if not reason:
            raise ValidationError("A reason is required to report an account.")
        if reporter.is_suspended:
            raise PermissionDenied("Suspended accounts can't report other accounts.")
        cls.check_target(reporter, reported)
        if cls.objects.filter(
            reporter=reporter, reported=reported, status=cls.Status.PENDING
        ).exists():
            raise ValidationError("You already have a pending report about this user.")
        return cls.objects.create(reporter=reporter, reported=reported, reason=reason)

    @classmethod
    def awaiting_review(cls):
        """Pending reports grouped per reported user, in order of their oldest report.

        Returns a list of ``{"user": ..., "reports": [...]}``: one card per person, because
        Suspend and Dismiss decide all of that person's pending reports at once.
        """
        groups = {}
        pending = cls.objects.filter(status=cls.Status.PENDING).select_related(
            "reporter", "reported"
        )
        for report in pending:
            groups.setdefault(report.reported_id, {"user": report.reported, "reports": []})
            groups[report.reported_id]["reports"].append(report)
        return list(groups.values())

    @classmethod
    def reported_user_count(cls):
        """How many people have pending reports (= cards in the admin's report queue)."""
        return cls.objects.filter(status=cls.Status.PENDING).values("reported").distinct().count()

    @staticmethod
    def check_target(actor, target):
        """Nobody can report (or be suspended by) themselves, and Admins can't be targeted."""
        if actor.pk == target.pk:
            raise ValidationError("You can't report yourself.")
        if target.is_admin_role:
            raise ValidationError("Admin accounts can't be reported.")
