from datetime import timedelta

from django.core.management.base import BaseCommand
from django.db.models import Count, Min

from core.models import BetaFeedback, BetaInvite, BetaVisit, Subscription


class Command(BaseCommand):
    help = "Show beta engagement counts without exporting account identities."

    def handle(self, **options):
        users = BetaInvite.objects.filter(redeemed_by__isnull=False).values_list("redeemed_by", flat=True)
        subscribed = Subscription.objects.filter(user_id__in=users).values("user_id").annotate(total=Count("pk"))
        visits = BetaVisit.objects.filter(user_id__in=users)
        first_visits = visits.values("user_id").annotate(first=Min("day"))
        returned = sum(
            visits.filter(user_id=row["user_id"], day__gt=row["first"], day__lte=row["first"] + timedelta(days=7)).exists()
            for row in first_visits
        )
        changed = BetaFeedback.objects.filter(user_id__in=users, changed_renewal=True).count()
        self.stdout.write(f"Activated (2+ subscriptions) {subscribed.filter(total__gte=2).count()}")
        self.stdout.write(f"Returned on days 1–7 {returned}")
        self.stdout.write(f"Reported a renewal decision change {changed}")
