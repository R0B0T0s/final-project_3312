from django.conf import settings
from django.core.exceptions import PermissionDenied
from django.db import models

from accounts.models import notify

from .validators import validate_item_date, validate_item_photo


class TransitionNotAllowed(PermissionDenied):
    """A status change that the item's current state or the acting user doesn't allow."""


class Tag(models.Model):
    name = models.CharField(max_length=40, unique=True)

    class Meta:
        ordering = ["name"]

    def __str__(self):
        return self.name


class ItemQuerySet(models.QuerySet):
    def public(self):
        """Everything visitors may see: every status except Pending."""
        return self.exclude(status=Item.Status.PENDING)

    def visible_to(self, user):
        """Public items, plus the user's own Pending posts."""
        if user.is_authenticated:
            return self.filter(models.Q(owner=user) | ~models.Q(status=Item.Status.PENDING))
        return self.public()

    def awaiting_review_by(self, reviewer):
        """Pending posts this reviewer may act on (never their own), oldest first."""
        return self.filter(status=Item.Status.PENDING).exclude(owner=reviewer).order_by("created")


class Item(models.Model):
    class Type(models.TextChoices):
        LOST = "LOST", "Lost"
        FOUND = "FOUND", "Found"

    class Location(models.TextChoices):
        LIBRARY = "LIBRARY", "Library"
        CAFETERIA = "CAFETERIA", "Cafeteria"
        STUDENT_CENTER = "STUDENT_CENTER", "Student Center"
        DORMS = "DORMS", "Dorms"
        GYM = "GYM", "Gym"
        PARKING = "PARKING", "Parking Lot"
        CLASSROOM_BUILDING = "CLASSROOM_BUILDING", "Classroom Building"
        OTHER = "OTHER", "Other"

    class Status(models.TextChoices):
        PENDING = "PENDING", "Pending"
        OPEN = "OPEN", "Open"
        CLAIMED = "CLAIMED", "Claimed"
        RETURNED = "RETURNED", "Returned"

    type = models.CharField(max_length=5, choices=Type.choices)
    title = models.CharField(max_length=100)
    description = models.TextField()
    location = models.CharField(max_length=20, choices=Location.choices)
    location_details = models.CharField(max_length=200, blank=True)
    date = models.DateField(
        help_text="When the item was lost or found.", validators=[validate_item_date]
    )
    photo = models.ImageField(
        upload_to="items/%Y/%m/",
        blank=True,
        validators=[validate_item_photo],
        help_text="Optional. JPEG, PNG, GIF or WebP, up to 5 MB.",
    )
    status = models.CharField(max_length=10, choices=Status.choices, default=Status.PENDING)
    owner = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="items"
    )
    claimed_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="claims",
    )
    claimed_at = models.DateTimeField(null=True, blank=True)
    claim_note = models.TextField(max_length=500, blank=True)
    tags = models.ManyToManyField(Tag, related_name="items")
    created = models.DateTimeField(auto_now_add=True)
    updated = models.DateTimeField(auto_now=True)

    objects = ItemQuerySet.as_manager()

    class Meta:
        ordering = ["-created"]

    def __str__(self):
        return f"{self.get_type_display()}: {self.title}"

    def save(self, *args, **kwargs):
        old_photo_name = None
        if self.pk:
            old_photo_name = Item.objects.filter(pk=self.pk).values_list("photo", flat=True).first()
        super().save(*args, **kwargs)
        # A replaced or cleared photo leaves its old file behind; remove it.
        if old_photo_name and old_photo_name != self.photo.name:
            self.photo.storage.delete(old_photo_name)

    EDITABLE_STATUSES = (Status.PENDING, Status.OPEN)

    def can_edit(self, user):
        """Only the owner may edit, and only while the post is Pending or Open."""
        return user.pk == self.owner_id and self.status in self.EDITABLE_STATUSES

    def save_edit(self, editor):
        """Save the owner's changes; edited content always goes back to review (-> Pending)."""
        if not self.can_edit(editor):
            raise TransitionNotAllowed("Only the owner can edit a Pending or Open post.")
        self.status = self.Status.PENDING
        self.save()

    def can_delete(self, user):
        """The owner or an Admin may delete a post in any status."""
        return user.is_authenticated and (user.pk == self.owner_id or user.is_admin_role)

    def approve(self, reviewer):
        """Faculty or Admin (not the owner) publish a Pending post: Pending -> Open."""
        self._check_reviewer(reviewer)
        self.status = self.Status.OPEN
        self.save(update_fields=["status", "updated"])

    def reject(self, reviewer, reason):
        """Faculty or Admin (not the owner) reject a Pending post with a reason.

        The post (and its photo) is deleted and the owner gets a notice with the reason.
        """
        reason = (reason or "").strip()
        if not reason:
            raise ValueError("A reason is required to reject a post.")
        self._check_reviewer(reviewer)
        owner, title = self.owner, self.title
        self.delete()
        notify(owner, f"Your post “{title}” was rejected and removed. Reason: {reason}")

    def delete(self, *args, **kwargs):
        photo_name, storage = self.photo.name, self.photo.storage
        result = super().delete(*args, **kwargs)
        if photo_name:
            storage.delete(photo_name)
        return result

    def _check_reviewer(self, reviewer):
        if not reviewer.is_faculty_or_above:
            raise TransitionNotAllowed("Only faculty and admins can review posts.")
        if reviewer.pk == self.owner_id:
            raise TransitionNotAllowed("You can't review your own post.")
        if self.status != self.Status.PENDING:
            raise TransitionNotAllowed("Only pending posts can be reviewed.")
