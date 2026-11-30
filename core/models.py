from django.contrib.auth.models import AbstractUser
from django.db import models


class User(AbstractUser):
    email = models.EmailField(unique=True)


class WatchHistory(models.Model):
    CONTENT_TYPE_CHOICES = [
        ('movie', 'Movie'),
        ('show', 'Show'),
        ('episode', 'Episode'),
        ('documentary', 'Documentary'),
        ('standup', 'Standup'),
        ('sports', 'Sports'),
        ('youtube', 'YouTube'),
        ('other', 'Other'),
    ]

    REACTION_CHOICES = [
        ('liked', 'Liked'),
        ('neutral', 'Neutral'),
        ('disliked', 'Disliked'),
    ]

    MOOD_CHOICES = [
        ('chill', 'Chill'),
        ('funny', 'Funny'),
        ('intense', 'Intense'),
        ('dark', 'Dark'),
        ('smart', 'Smart'),
        ('background', 'Background'),
        ('date_night', 'Date Night'),
        ('family', 'Family'),
        ('weird', 'Weird'),
        ('other', 'Other'),
    ]

    user = models.ForeignKey(User, on_delete=models.CASCADE)
    title = models.CharField(max_length=255)
    service_name = models.CharField(max_length=100)
    watched_at = models.DateTimeField()
    content_type = models.CharField(max_length=50, choices=CONTENT_TYPE_CHOICES, default='other')
    reaction = models.CharField(max_length=50, choices=REACTION_CHOICES, default='neutral')
    rating = models.PositiveSmallIntegerField(null=True, blank=True)
    notes = models.TextField(blank=True)
    genre = models.CharField(max_length=100, blank=True)
    mood = models.CharField(max_length=50, choices=MOOD_CHOICES, default='other')
    recommended_by = models.CharField(max_length=100, blank=True)
    would_recommend = models.BooleanField(default=False)
    watch_later = models.BooleanField(default=False)

    status = models.CharField(max_length=12, choices=[
        ("planned", "Watch later"), ("watching", "In progress"), ("watched", "Watched")
    ], blank=True)
    season = models.PositiveSmallIntegerField(null=True, blank=True)
    episode = models.PositiveSmallIntegerField(null=True, blank=True)
    resume_minutes = models.PositiveIntegerField(null=True, blank=True)

    imported_key = models.CharField(max_length=64, null=True, blank=True, editable=False)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=("user", "imported_key"), name="unique_imported_watch"),
        ]

    @property
    def viewing_status(self):
        return self.status or ("planned" if self.watch_later else "watched")

    def __str__(self):
        return f'{self.title} - {self.service_name}'


class Subscription(models.Model):
    user = models.ForeignKey(User, on_delete=models.CASCADE)
    service = models.CharField(max_length=100)
    plan = models.CharField(max_length=100, blank=True)
    price = models.DecimalField(max_digits=9, decimal_places=2, null=True, blank=True)
    currency = models.CharField(max_length=3, choices=[(c, c) for c in ("USD", "CAD", "GBP", "EUR", "AUD", "MXN", "JPY")], default="USD")
    cadence = models.CharField(max_length=7, choices=[("monthly", "Monthly"), ("annual", "Annual")])
    renewal = models.DateField(null=True, blank=True)

    class Meta:
        ordering = ["service", "pk"]


class Preferences(models.Model):
    user = models.OneToOneField(User, on_delete=models.CASCADE)
    genres = models.CharField(max_length=250, blank=True, help_text="Separate genres with commas.")
    region = models.CharField(max_length=2, choices=[("US", "United States"), ("CA", "Canada"), ("GB", "United Kingdom")], default="US")


class BetaInvite(models.Model):
    email = models.EmailField()
    code_hash = models.CharField(max_length=64, unique=True)
    expires_at = models.DateTimeField()
    redeemed_at = models.DateTimeField(null=True, blank=True)
    redeemed_by = models.OneToOneField(User, null=True, blank=True, on_delete=models.CASCADE)


class BetaVisit(models.Model):
    user = models.ForeignKey(User, on_delete=models.CASCADE)
    day = models.DateField()

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=("user", "day"), name="unique_beta_visit_day"),
        ]


class BetaFeedback(models.Model):
    user = models.OneToOneField(User, on_delete=models.CASCADE)
    changed_renewal = models.BooleanField()
