from django import forms
from django.conf import settings
from django.contrib.auth.forms import UserCreationForm

from .models import Preferences, Subscription, User, WatchHistory


class SignupForm(UserCreationForm):
    class Meta(UserCreationForm.Meta):
        model = User
        fields = ("username", "email")

    email = forms.EmailField()
    invite_code = forms.CharField(max_length=128, label="Invitation code")

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        if not settings.BETA_INVITE_ONLY:
            self.fields.pop("invite_code")
        self.order_fields(("invite_code", "username", "email", "password1", "password2"))

    def clean_email(self):
        email = self.cleaned_data["email"].lower()
        if User.objects.filter(email__iexact=email).exists():
            raise forms.ValidationError("An account already uses this email.")
        return email


class DeleteAccountForm(forms.Form):
    password = forms.CharField(widget=forms.PasswordInput, label="Confirm your password")


class BetaFeedbackForm(forms.Form):
    changed_renewal = forms.TypedChoiceField(
        label="Has StreamFolio changed a renewal decision for you?",
        choices=(("yes", "Yes"), ("no", "No")),
        coerce=lambda answer: answer == "yes",
    )


class WatchForm(forms.ModelForm):
    watched_at = forms.DateTimeField(required=False, widget=forms.DateTimeInput(format="%Y-%m-%dT%H:%M", attrs={"type": "datetime-local"}))
    rating = forms.IntegerField(min_value=1, max_value=10, required=False, label="Rating out of 10")

    class Meta:
        model = WatchHistory
        fields = (
            "title", "service_name", "content_type", "status", "watched_at", "season",
            "episode", "resume_minutes", "rating", "reaction", "genre", "mood",
            "recommended_by", "would_recommend", "notes",
        )
        widgets = {"notes": forms.Textarea(attrs={"rows": 3})}


class SubscriptionForm(forms.ModelForm):
    price = forms.DecimalField(min_value=0, max_digits=9, decimal_places=2, required=False)

    class Meta:
        model = Subscription
        fields = ("service", "plan", "price", "currency", "cadence", "renewal")
        widgets = {"renewal": forms.DateInput(attrs={"type": "date"}, format="%Y-%m-%d")}


class PreferencesForm(forms.ModelForm):
    class Meta:
        model = Preferences
        fields = ("genres", "region")
