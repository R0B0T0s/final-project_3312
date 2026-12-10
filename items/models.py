from django.conf import settings
from django.db import models


class Tag(models.Model):
    name = models.CharField(max_length=40, unique=True)

    class Meta:
        ordering = ["name"]

    def __str__(self):
        return self.name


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
    date = models.DateField(help_text="When the item was lost or found.")
    photo = models.ImageField(upload_to="items/%Y/%m/", blank=True)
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

    class Meta:
        ordering = ["-created"]

    def __str__(self):
        return f"{self.get_type_display()}: {self.title}"
