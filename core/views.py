from collections import defaultdict
from datetime import date, timedelta
from zoneinfo import ZoneInfo
from decimal import Decimal, ROUND_HALF_UP
from secrets import token_urlsafe

from django.conf import settings as app_settings
from django.contrib.auth import login, logout
from django.contrib.auth.decorators import login_required
from django.contrib.auth.views import PasswordResetView
from django.core.cache import cache
from django.db import IntegrityError, transaction
from django.db.models import Count, Q
from django.http import HttpResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_POST
from rest_framework import viewsets
from rest_framework.exceptions import PermissionDenied
from rest_framework.permissions import AllowAny, IsAuthenticated

from .beta import invite_digest
from .discovery import MODES, recommendations
from .forms import BetaFeedbackForm, DeleteAccountForm, PreferencesForm, SignupForm, SubscriptionForm, WatchForm
from .history_import import PROVIDERS, import_history, review_history, review_pasted_history
from .models import BetaFeedback, BetaInvite, BetaVisit, Preferences, Subscription, User, WatchHistory
from .release_calendar import REGIONS, TIME_ZONES, streaming_releases
from .serializers import UserSerializer, WatchHistorySerializer


def home(request):
    return render(request, "core/home.html")


@never_cache
def signup(request):
    if request.user.is_authenticated:
        return redirect("overview")
    form = SignupForm(request.POST if request.method == "POST" else None)
    if request.method == "POST" and form.is_valid():
        try:
            with transaction.atomic():
                if app_settings.BETA_INVITE_ONLY:
                    now = timezone.now()
                    claimed = BetaInvite.objects.filter(
                        code_hash=invite_digest(form.cleaned_data["invite_code"]),
                        email__iexact=form.cleaned_data["email"],
                        redeemed_at__isnull=True, expires_at__gt=now,
                    ).update(redeemed_at=now)
                    if not claimed:
                        form.add_error("invite_code", "This code is invalid, expired, used, or belongs to another email.")
                if not form.errors:
                    user = form.save()
                    if app_settings.BETA_INVITE_ONLY:
                        BetaInvite.objects.filter(
                            code_hash=invite_digest(form.cleaned_data["invite_code"]),
                        ).update(redeemed_by=user)
        except IntegrityError:
            form.add_error(None, "This username or email is already in use.")
        if not form.errors:
            login(request, user)
            return redirect("overview")
    return render(request, "core/auth.html", {
        "form": form, "heading": "Create your account", "signup": True,
        "invite_only": app_settings.BETA_INVITE_ONLY,
    })


class BetaPasswordResetView(PasswordResetView):
    def dispatch(self, request, *args, **kwargs):
        if not (app_settings.DEBUG or app_settings.EMAIL_HOST or app_settings.RESEND_API_KEY):
            return render(request, "core/password_reset.html", {
                "heading": "Account recovery",
                "message": (
                    "Contact beta support to recover your account." if app_settings.SUPPORT_EMAIL
                    else "Password reset email is currently unavailable."
                ),
                "support_email": app_settings.SUPPORT_EMAIL,
            }, status=503)
        return super().dispatch(request, *args, **kwargs)


def privacy(request):
    return render(request, "core/privacy.html", {"support_email": app_settings.SUPPORT_EMAIL})


def health(request):
    return HttpResponse("ok", content_type="text/plain")


@login_required
@never_cache
def account_delete(request):
    form = DeleteAccountForm(request.POST if request.method == "POST" else None)
    if request.method == "POST" and form.is_valid():
        if request.user.check_password(form.cleaned_data["password"]):
            user = request.user
            with transaction.atomic():
                BetaInvite.objects.filter(email__iexact=user.email).delete()
                user.delete()
            logout(request)
            return redirect("home")
        form.add_error("password", "The password is incorrect.")
    return render(request, "core/delete_account.html", {"form": form})


@login_required
def beta_feedback(request):
    response = BetaFeedback.objects.filter(user=request.user).first()
    form = BetaFeedbackForm(
        request.POST if request.method == "POST" else None,
        initial={"changed_renewal": "yes" if response.changed_renewal else "no"} if response else None,
    )
    if request.method == "POST" and form.is_valid():
        BetaFeedback.objects.update_or_create(user=request.user, defaults=form.cleaned_data)
        return redirect("overview")
    return render(request, "core/editor.html", {"form": form, "heading": "Beta feedback", "back": "overview"})


def entries_for(user):
    return WatchHistory.objects.filter(user=user)


def status_filter(status):
    legacy = Q(status="")
    if status == "planned":
        return Q(status=status) | (legacy & Q(watch_later=True))
    if status == "watched":
        return Q(status=status) | (legacy & Q(watch_later=False))
    return Q(status=status)


def due_soon(user):
    today = timezone.localdate()
    return Subscription.objects.filter(user=user, renewal__range=(today, today + timedelta(days=30))).order_by("renewal")


@login_required
@never_cache
def streaming_services(request):
    context = {"providers": PROVIDERS}
    active = request.session.get("history_import_preview")
    if request.method == "POST":
        if request.POST.get("action") in {"confirm", "cancel"}:
            if not active or request.POST.get("preview_id") != active:
                context["error"] = "This preview expired or was replaced. Paste the history or choose the file again."
                return render(request, "core/streaming_services.html", context)
            review = cache.get(active) if active else None
            if request.POST.get("action") == "cancel":
                if active:
                    cache.delete(active)
                request.session.pop("history_import_preview", None)
                return redirect("streaming-services")
            if not review or review["user"] != request.user.pk:
                context["error"] = "This preview expired. Paste the history or choose the file again."
            else:
                import_history(request.user, review["provider"], review["rows"])
                cache.delete(active)
                request.session.pop("history_import_preview", None)
                return redirect("history")
        else:
            provider = request.POST.get("provider", "")
            upload = request.FILES.get("history_file")
            pasted = request.POST.get("history_text", "").strip()
            if provider not in PROVIDERS or (upload is None and not pasted):
                context["error"] = "Select a streaming service and paste viewing history or choose a CSV."
            elif upload is not None and pasted:
                context["error"] = "Choose pasted history or a CSV for each import."
            else:
                try:
                    today = timezone.localdate()
                    if pasted:
                        rows, rejected, duplicates = review_pasted_history(pasted, provider, today)
                    else:
                        rows, rejected, duplicates = review_history(upload, provider, today)
                except ValueError as exc:
                    context["error"] = str(exc)
                else:
                    if active:
                        cache.delete(active)
                    key = f"history-import:{token_urlsafe(24)}"
                    cache.set(key, {"provider": provider, "rows": rows, "user": request.user.pk}, 900)
                    request.session["history_import_preview"] = key
                    existing = set(entries_for(request.user).filter(imported_key__in=rows).values_list("imported_key", flat=True))
                    context.update({
                        "review_ready": True, "preview_id": key, "provider_name": PROVIDERS[provider][0],
                        "sample": list(rows.values())[:10], "new_rows": len(rows) - len(existing),
                        "rejected": rejected, "duplicates": duplicates + len(existing),
                    })
    return render(request, "core/streaming_services.html", context)


@login_required
def overview(request):
    entries = entries_for(request.user)
    plans = Subscription.objects.filter(user=request.user)
    BetaVisit.objects.get_or_create(user=request.user, day=timezone.localdate())
    return render(request, "core/overview.html", {
        "setup_services": plans.count(),
        "setup_watched": entries.filter(status_filter("watched")).exists(),
        "setup_review": plans.filter(price__isnull=False, renewal__isnull=False).exists(),
        "watching": entries.filter(status="watching").order_by("-watched_at")[:4],
        "planned": entries.filter(status_filter("planned")).count(),
        "completed": entries.filter(status_filter("watched")).count(),
        "renewals": due_soon(request.user)[:5],
    })


@login_required
def calendar(request):
    prefs = Preferences.objects.filter(user=request.user).first()
    region = request.GET.get("region", prefs.region if prefs else "US")
    if region not in REGIONS:
        region = "US"
    default_zone = "Europe/London" if region == "GB" else "America/Chicago"
    zone = request.GET.get("tz", default_zone)
    if zone not in TIME_ZONES:
        zone = default_zone
    today = timezone.localdate(timezone=ZoneInfo(zone))
    try:
        day = date.fromisoformat(request.GET.get("date", ""))
    except ValueError:
        day = today
    if abs((day - today).days) > 90:
        day = today
    week_start = day - timedelta(days=day.weekday())
    week = [week_start + timedelta(days=offset) for offset in range(7)]
    releases = streaming_releases(day, region, zone)
    platform = request.GET.get("platform", "")
    tracked_only = request.GET.get("tracked") == "1"
    platforms = sorted({item["platform"] for item in releases or []}, key=str.casefold)
    filtered = releases or []
    if platform:
        filtered = [item for item in filtered if item["platform"] == platform]
    if tracked_only:
        tracked = {title.strip().casefold() for title in entries_for(request.user).values_list("title", flat=True)}
        filtered = [item for item in filtered if item["show"].strip().casefold() in tracked]
    return render(request, "core/calendar.html", {
        "day": day, "week": week, "today": today, "region": region, "regions": REGIONS,
        "zone": zone, "zones": TIME_ZONES, "platform": platform, "platforms": platforms,
        "releases": filtered, "feed_unavailable": releases is None, "tracked_only": tracked_only,
        "previous_week": day - timedelta(days=7), "next_week": day + timedelta(days=7),
    })


@login_required
def history(request):
    entries = entries_for(request.user)
    search = request.GET.get("q", "").strip()
    service = request.GET.get("service", "").strip()
    status = request.GET.get("status", "")
    mood = request.GET.get("mood", "")
    reaction = request.GET.get("reaction", "")
    sort = request.GET.get("sort", "")
    if search:
        entries = entries.filter(Q(title__icontains=search) | Q(genre__icontains=search))
    if service:
        entries = entries.filter(service_name__icontains=service)
    if status in {"planned", "watching", "watched"}:
        entries = entries.filter(status_filter(status))
    if mood:
        entries = entries.filter(mood=mood)
    if reaction:
        entries = entries.filter(reaction=reaction)
    ordering = {"title": ("title",), "rating": ("-rating", "title")}.get(sort, ("-watched_at",))
    return render(request, "core/history.html", {
        "entries": entries.order_by(*ordering, "-pk"), "q": search, "service": service,
        "status": status, "mood": mood, "reaction": reaction, "sort": sort,
        "statuses": WatchHistory._meta.get_field("status").choices,
        "moods": WatchHistory.MOOD_CHOICES, "reactions": WatchHistory.REACTION_CHOICES,
    })


@login_required
def watch_edit(request, pk=None):
    entry = get_object_or_404(entries_for(request.user), pk=pk) if pk else None
    form = WatchForm(
        request.POST if request.method == "POST" else None, instance=entry,
        initial={"status": entry.viewing_status} if entry else {
            "title": request.GET.get("title", "")[:255],
            "status": "watched" if request.GET.get("status") == "watched" else "planned",
        },
    )
    if request.method == "POST" and form.is_valid():
        item = form.save(commit=False)
        item.user = request.user
        item.status = item.status or (entry.viewing_status if entry else "watched")
        item.watch_later = item.status == "planned"
        item.watched_at = item.watched_at or timezone.now()
        item.save()
        return redirect("history")
    return render(request, "core/editor.html", {
        "form": form, "heading": "Edit title" if entry else "Add a title",
        "back": "history", "delete_route": "watch-delete", "record": entry,
    })


@login_required
@require_POST
def watch_delete(request, pk):
    get_object_or_404(entries_for(request.user), pk=pk).delete()
    return redirect("history")


@login_required
def discover(request):
    prefs = Preferences.objects.filter(user=request.user).first()
    entries = entries_for(request.user)
    preferred = {genre.strip().casefold() for genre in (prefs.genres if prefs else "").split(",") if genre.strip()}
    if not preferred:
        genres = entries.exclude(reaction="disliked").exclude(genre="").values_list("genre", flat=True)
        preferred = {genre.strip().casefold() for value in genres for genre in value.split(",") if genre.strip()}
    mode = request.GET.get("mode", "exact")
    if mode not in MODES:
        mode = "exact"
    saved_titles = {title.casefold() for title in entries.values_list("title", flat=True)}
    return render(request, "core/discover.html", {
        "mode": mode, "modes": MODES, "description": MODES[mode][1],
        "titles": list(recommendations(mode, preferred, saved_titles)),
        "preferred": sorted(preferred), "region": prefs.region if prefs else "US",
    })


@login_required
def subscriptions(request):
    upcoming = list(due_soon(request.user))
    plans = list(Subscription.objects.filter(user=request.user))
    totals = defaultdict(Decimal)
    window = timezone.now() - timedelta(days=30)
    activity = entries_for(request.user).filter(status_filter("watched"), watched_at__gte=window, watched_at__lte=timezone.now())
    counts = defaultdict(int)
    for row in activity.values("service_name").annotate(total=Count("pk")):
        counts[row["service_name"].strip().casefold()] += row["total"]
    for plan in plans:
        plan.watches = counts[plan.service.strip().casefold()]
        if plan.price is not None:
            totals[plan.currency] += plan.price * (12 if plan.cadence == "monthly" else 1)
    amounts = [
        (currency, (annual / 12).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP), annual)
        for currency, annual in sorted(totals.items())
    ]
    return render(request, "core/subscriptions.html", {
        "plans": plans, "totals": amounts, "renewals": upcoming,
        "missing": sum(plan.price is None for plan in plans),
    })


@login_required
def subscription_edit(request, pk=None):
    plan = get_object_or_404(Subscription, user=request.user, pk=pk) if pk else None
    form = SubscriptionForm(request.POST if request.method == "POST" else None, instance=plan)
    if request.method == "POST" and form.is_valid():
        item = form.save(commit=False)
        item.user = request.user
        item.save()
        return redirect("subscriptions")
    return render(request, "core/editor.html", {
        "form": form, "heading": "Edit subscription" if plan else "Add subscription",
        "back": "subscriptions", "delete_route": "subscription-delete", "record": plan,
    })


@login_required
@require_POST
def subscription_delete(request, pk):
    get_object_or_404(Subscription, user=request.user, pk=pk).delete()
    return redirect("subscriptions")


@login_required
def settings(request):
    prefs = Preferences.objects.filter(user=request.user).first()
    form = PreferencesForm(request.POST if request.method == "POST" else None, instance=prefs)
    if request.method == "POST" and form.is_valid():
        preference = form.save(commit=False)
        if prefs:
            preference.save()
        else:
            Preferences.objects.update_or_create(user=request.user, defaults=form.cleaned_data)
        return redirect("settings")
    return render(request, "core/editor.html", {
        "form": form, "heading": "Settings", "description": "Your watch activity, notes, and subscriptions are private.",
        "back": "overview", "show_account": True,
    })


class UserViewSet(viewsets.ModelViewSet):
    serializer_class = UserSerializer

    def get_permissions(self):
        return [AllowAny()] if self.action == "create" and not app_settings.BETA_INVITE_ONLY else [IsAuthenticated()]

    def create(self, request, *args, **kwargs):
        if app_settings.BETA_INVITE_ONLY:
            raise PermissionDenied("Beta registrations require an invitation through the website.")
        return super().create(request, *args, **kwargs)

    def get_queryset(self):
        return User.objects.filter(pk=self.request.user.pk)


class WatchHistoryViewSet(viewsets.ModelViewSet):
    serializer_class = WatchHistorySerializer
    permission_classes = [IsAuthenticated]

    def get_queryset(self):
        return entries_for(self.request.user).order_by("-watched_at")

    def perform_create(self, serializer):
        serializer.save(user=self.request.user)
