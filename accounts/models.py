import secrets

from django.contrib.auth.models import AbstractUser, UserManager
from django.db import models
from django.utils import timezone


class CustomUserManager(UserManager):
    """createsuperuser (and create_superuser) always produce an Admin-role user."""

    def create_superuser(self, username, email=None, password=None, **extra_fields):
        extra_fields.setdefault("role", User.Role.ADMIN)
        return super().create_superuser(username, email, password, **extra_fields)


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
    def is_faculty_or_above(self):
        return self.role in (self.Role.FACULTY, self.Role.ADMIN)

    @property
    def is_admin_role(self):
        return self.role == self.Role.ADMIN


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
