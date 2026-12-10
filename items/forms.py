from datetime import timedelta

from django import forms
from django.utils import timezone

from .models import Item
from .validators import MAX_DAYS_AGO


class ItemForm(forms.ModelForm):
    class Meta:
        model = Item
        fields = [
            "type",
            "title",
            "description",
            "location",
            "location_details",
            "date",
            "photo",
            "tags",
        ]
        widgets = {
            "type": forms.RadioSelect,
            "description": forms.Textarea(attrs={"rows": 4}),
            "date": forms.DateInput(attrs={"type": "date"}, format="%Y-%m-%d"),
            "tags": forms.CheckboxSelectMultiple,
        }
        labels = {"type": "I…", "date": "Date lost or found"}
        help_texts = {
            "location_details": "Optional, e.g. “2nd floor, near the printers”.",
            "tags": "Pick at least one.",
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        # Drop the blank "---------" choice, which renders as an empty third radio button.
        self.fields["type"].choices = Item.Type.choices
        # Let the browser's date picker offer only allowed dates; the model validator enforces it.
        today = timezone.localdate()
        self.fields["date"].widget.attrs.update(
            min=(today - timedelta(days=MAX_DAYS_AGO)).isoformat(), max=today.isoformat()
        )


class ClaimForm(forms.Form):
    note = forms.CharField(
        max_length=Item._meta.get_field("claim_note").max_length,
        widget=forms.Textarea(attrs={"rows": 3}),
        help_text="Up to 500 characters. Only the poster will see this.",
    )
