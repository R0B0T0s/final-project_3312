from django import forms
from django.contrib.auth.forms import UserCreationForm
from django.core.exceptions import ValidationError
from django.db import transaction
from django.utils import timezone

from .models import AccountReport, InviteCode, SuspensionDuration, User


class SignupForm(UserCreationForm):
    invite_code = forms.CharField(
        required=False,
        max_length=32,
        help_text="Faculty only: enter the one-time code from the admin. Leave blank otherwise.",
    )

    class Meta(UserCreationForm.Meta):
        model = User
        fields = ("username", "email")

    def clean_email(self):
        email = self.cleaned_data["email"]
        if User.objects.filter(email__iexact=email).exists():
            raise ValidationError("An account with this email already exists.")
        return email

    def clean_invite_code(self):
        code = self.cleaned_data["invite_code"].strip()
        if not code:
            return None
        invite = InviteCode.objects.filter(code=code).first()
        if invite is None:
            raise ValidationError("That invite code is not valid.")
        if invite.is_used:
            raise ValidationError("That invite code has already been used.")
        return invite

    @transaction.atomic
    def save(self, commit=True):
        user = super().save(commit=False)
        invite = self.cleaned_data.get("invite_code")
        if invite:
            user.role = User.Role.FACULTY
        if commit:
            user.save()
            if invite:
                invite.used_by = user
                invite.used_at = timezone.now()
                invite.save(update_fields=["used_by", "used_at"])
        return user


class ReportForm(forms.Form):
    reason = forms.CharField(
        max_length=AccountReport._meta.get_field("reason").max_length,
        widget=forms.Textarea(attrs={"rows": 4}),
        help_text="Up to 500 characters. Only the admin will see this.",
    )


class SuspendForm(forms.Form):
    duration = forms.ChoiceField(choices=SuspensionDuration.choices)
