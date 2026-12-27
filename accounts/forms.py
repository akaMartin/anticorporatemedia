import datetime

from django import forms
from django.contrib.auth import get_user_model
from django.contrib.auth.forms import UserCreationForm
from django.utils import timezone

MINIMUM_AGE = 18


def age_on(date_of_birth: datetime.date, today: datetime.date) -> int:
    """Whole years old on `today`. A 29 February birthday counts from 1 March
    in non-leap years."""
    had_birthday_this_year = (today.month, today.day) >= (date_of_birth.month, date_of_birth.day)
    return today.year - date_of_birth.year - (0 if had_birthday_this_year else 1)


class SignupForm(UserCreationForm):
    # Not a model field: it's checked here and then discarded, never saved.
    date_of_birth = forms.DateField(
        label="Date of birth",
        help_text="Used only to confirm you're 18 or older. We don't store it.",
        widget=forms.DateInput(attrs={"type": "date"}),
    )

    class Meta(UserCreationForm.Meta):
        model = get_user_model()
        fields = ("username", "display_name", "email")
        labels = {"display_name": "Your name"}
        help_texts = {"display_name": "What friends will see, e.g. Ana Silva."}

    def __init__(self, *args, inviter=None, **kwargs):
        super().__init__(*args, **kwargs)
        # The invite is the inviter's friend request; leaving this ticked
        # accepts it (decision 0006). No offer if their account is gone.
        if inviter is not None:
            self.fields["befriend_inviter"] = forms.BooleanField(
                label=f"Be friends with {inviter}",
                help_text="Untick this if you'd rather not. You can add friends later.",
                initial=True,
                required=False,
            )

    def clean_email(self):
        email = self.cleaned_data["email"]
        if get_user_model().objects.filter(email__iexact=email).exists():
            raise forms.ValidationError("An account with this email address already exists.")
        return email

    def clean_date_of_birth(self):
        date_of_birth = self.cleaned_data["date_of_birth"]
        if age_on(date_of_birth, timezone.localdate()) < MINIMUM_AGE:
            raise forms.ValidationError("You must be 18 or older to join.")
        return date_of_birth

    def save(self, commit=True):
        user = super().save(commit=False)
        user.adult_confirmed_at = timezone.now()
        if commit:
            user.save()
        return user
