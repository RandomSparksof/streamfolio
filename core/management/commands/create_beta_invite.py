from datetime import timedelta
from secrets import token_urlsafe

from django.core.exceptions import ValidationError
from django.core.management.base import BaseCommand, CommandError
from django.core.validators import validate_email
from django.utils import timezone

from core.beta import invite_digest
from core.models import BetaInvite


class Command(BaseCommand):
    help = "Generate an email-bound, single-use invitation code for private delivery."

    def add_arguments(self, parser):
        parser.add_argument("email")
        parser.add_argument("--days", type=int, default=7)

    def handle(self, email, days, **options):
        email = email.strip().lower()
        try:
            validate_email(email)
        except ValidationError as exc:
            raise CommandError("Enter a valid email address.") from exc
        if days < 1:
            raise CommandError("The expiry must be at least one day.")
        code = token_urlsafe(24)
        BetaInvite.objects.create(
            email=email, code_hash=invite_digest(code),
            expires_at=timezone.now() + timedelta(days=days),
        )
        self.stdout.write(code)
