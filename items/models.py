from django.conf import settings
from django.core.exceptions import PermissionDenied
from django.db import models
from django.utils import timezone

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
        """The owner may edit a Pending or Open post, unless they are suspended."""
        return (
            user.pk == self.owner_id
            and self.status in self.EDITABLE_STATUSES
            and not user.is_suspended
        )

    def save_edit(self, editor):
        """Save the owner's changes; edited content always goes back to review (-> Pending)."""
        if not self.can_edit(editor):
            raise TransitionNotAllowed(
                "Only the owner can edit a Pending or Open post, and not while suspended."
            )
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

    def can_claim(self, user):
        """Any logged-in user except the owner (suspended users included) may claim an Open item."""
        return (
            user.is_authenticated and user.pk != self.owner_id and self.status == self.Status.OPEN
        )

    def contact_role(self, user):
        """Return "owner" or "claimant" if ``user`` is one of the two people in the hand-off.

        Only they see each other's email (and the owner sees the claim note); anyone else
        gets ``None``.
        """
        if not user.is_authenticated or self.claimed_by_id is None:
            return None
        if self.status not in (self.Status.CLAIMED, self.Status.RETURNED):
            return None
        if user.pk == self.owner_id:
            return "owner"
        if user.pk == self.claimed_by_id:
            return "claimant"
        return None

    def claim(self, user, note):
        """Assert ownership of an Open item (or, on a Lost post, say you found it): -> Claimed.

        The owner gets a notice so they can follow up with the claimant.
        """
        note = (note or "").strip()
        if not self.can_claim(user):
            if user.pk == self.owner_id:
                raise TransitionNotAllowed("You can't claim your own post.")
            raise TransitionNotAllowed("Only open items can be claimed.")
        if not note:
            raise ValueError("A note is required to claim an item.")
        self.status = self.Status.CLAIMED
        self.claimed_by = user
        self.claimed_at = timezone.now()
        self.claim_note = note
        self.save(update_fields=["status", "claimed_by", "claimed_at", "claim_note", "updated"])
        notify(
            self.owner,
            f"{user.username} claimed your post “{self.title}”. "
            "Check the claim note and contact them to arrange the hand-off.",
        )

    def release_claim(self, user):
        """Undo a claim (claimant cancels, owner or Admin releases): Claimed -> Open."""
        if self.status != self.Status.CLAIMED:
            raise TransitionNotAllowed("Only claimed items can be released.")
        if not self.can_release_claim(user):
            raise TransitionNotAllowed("Only the claimant, the poster or an admin can do that.")
        claimant = self.claimed_by
        self.status = self.Status.OPEN
        self.claimed_by = None
        self.claimed_at = None
        self.claim_note = ""
        self.save(update_fields=["status", "claimed_by", "claimed_at", "claim_note", "updated"])
        # Tell the other party: a cancel goes to the poster, a release goes to the claimant.
        if user.pk == claimant.pk:
            notify(
                self.owner,
                f"{claimant.username} cancelled their claim on your post “{self.title}”. "
                "It is open again.",
            )
        else:
            notify(
                claimant,
                f"Your claim on “{self.title}” was released by the poster or an admin. "
                "You are no longer the claimant.",
            )

    def can_release_claim(self, user):
        """The claimant (cancel), the owner or an Admin (release) may undo a claim."""
        return (
            user.is_authenticated
            and self.status == self.Status.CLAIMED
            and (user.pk in (self.owner_id, self.claimed_by_id) or user.is_admin_role)
        )

    def mark_returned(self, user):
        """The owner or an Admin records that a claimed item made it back: Claimed -> Returned."""
        if self.status != self.Status.CLAIMED:
            raise TransitionNotAllowed("Only claimed items can be marked returned.")
        if not self.can_mark_returned(user):
            raise TransitionNotAllowed("Only the poster or an admin can mark an item returned.")
        self.status = self.Status.RETURNED
        self.save(update_fields=["status", "updated"])

    def can_mark_returned(self, user):
        """The owner or an Admin may mark a Claimed item Returned (suspended owners included)."""
        return (
            user.is_authenticated
            and self.status == self.Status.CLAIMED
            and (user.pk == self.owner_id or user.is_admin_role)
        )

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
