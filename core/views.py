from collections import defaultdict
from datetime import timedelta
from decimal import Decimal, ROUND_HALF_UP

from django.contrib.auth import login
from django.contrib.auth.decorators import login_required
from django.db.models import Count, Q
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.views.decorators.http import require_POST
from rest_framework import viewsets
from rest_framework.permissions import AllowAny, IsAuthenticated

from .discovery import MODES, recommendations
from .forms import PreferencesForm, SignupForm, SubscriptionForm, WatchForm
from .models import Preferences, Subscription, User, WatchHistory
from .serializers import UserSerializer, WatchHistorySerializer


def home(request):
    return render(request, "core/home.html")


def signup(request):
    if request.user.is_authenticated:
        return redirect("overview")
    form = SignupForm(request.POST if request.method == "POST" else None)
    if request.method == "POST" and form.is_valid():
        login(request, form.save())
        return redirect("overview")
    return render(request, "core/auth.html", {"form": form, "heading": "Create your account", "signup": True})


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
def overview(request):
    entries = entries_for(request.user)
    return render(request, "core/overview.html", {
        "watching": entries.filter(status="watching").order_by("-watched_at")[:4],
        "planned": entries.filter(status_filter("planned")).count(),
        "completed": entries.filter(status_filter("watched")).count(),
        "renewals": due_soon(request.user)[:5],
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
            "title": request.GET.get("title", "")[:255], "status": "planned",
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
        "back": "overview",
    })


class UserViewSet(viewsets.ModelViewSet):
    serializer_class = UserSerializer

    def get_permissions(self):
        return [AllowAny()] if self.action == "create" else [IsAuthenticated()]

    def get_queryset(self):
        return User.objects.filter(pk=self.request.user.pk)


class WatchHistoryViewSet(viewsets.ModelViewSet):
    serializer_class = WatchHistorySerializer
    permission_classes = [IsAuthenticated]

    def get_queryset(self):
        return entries_for(self.request.user).order_by("-watched_at")

    def perform_create(self, serializer):
        serializer.save(user=self.request.user)
