from django import forms

from .models import Item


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
