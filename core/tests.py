from datetime import timedelta

from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from .models import Preferences, Subscription, User, WatchHistory


class MVPTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.owner = User.objects.create_user("owner", "owner@example.test", "deep-test-password!")
        cls.other = User.objects.create_user("other", "other@example.test", "second-test-password!")
        cls.legacy_entry = WatchHistory.objects.create(
            user=cls.other, title="Private old record", service_name="Sample Plus",
            notes="Private owner note", watch_later=True, watched_at=timezone.now(),
        )

    def test_public_home_and_signup(self):
        page = self.client.get(reverse("home"))
        self.assertContains(page, "Demo data")
        self.assertContains(page, reverse("signup"))
        self.assertNotContains(page, "Private old record")
        self.assertRedirects(
            self.client.get(reverse("overview")), "/login/?next=/dashboard/",
        )
        result = self.client.post(reverse("signup"), {
            "username": "newviewer", "email": "new@example.test",
            "password1": "New-viewer-password-55", "password2": "New-viewer-password-55",
        })
        self.assertRedirects(result, reverse("overview"))
        self.assertContains(self.client.get(reverse("overview")), "No titles in progress")

    def test_watch_crud_filters_and_privacy(self):
        self.client.force_login(self.owner)
        fields = {
            "title": "My series", "service_name": "Sample Plus", "content_type": "show",
            "status": "watching", "season": 1, "episode": 3, "resume_minutes": 22,
            "genre": "Sci-fi", "reaction": "liked", "mood": "chill", "rating": 9,
            "notes": "Private", "recommended_by": "A friend", "would_recommend": True,
        }
        self.assertRedirects(self.client.post(reverse("watch-add"), fields), reverse("history"))
        entry = WatchHistory.objects.get(user=self.owner)
        self.assertContains(self.client.get(reverse("overview")), "Episode 3")
        edit = reverse("watch-edit", args=[entry.pk])
        fields["episode"] = 4
        self.assertRedirects(self.client.post(edit, fields), reverse("history"))
        entry.refresh_from_db()
        self.assertEqual(entry.episode, 4)
        filtered = self.client.get(reverse("history"), {"q": "series", "status": "watching", "sort": "rating"})
        self.assertContains(filtered, "My series")
        self.assertNotContains(filtered, "Private old record")
        self.assertEqual(self.client.get(reverse("watch-edit", args=[self.legacy_entry.pk])).status_code, 404)
        self.assertEqual(self.client.post(reverse("watch-delete", args=[self.legacy_entry.pk])).status_code, 404)
        self.assertRedirects(self.client.post(reverse("watch-delete", args=[entry.pk])), reverse("history"))
        self.assertFalse(WatchHistory.objects.filter(pk=entry.pk).exists())

    def test_legacy_watchlist(self):
        self.client.force_login(self.other)
        self.assertContains(self.client.get(reverse("history"), {"status": "planned"}), "Private old record")
        self.assertEqual(self.client.get(reverse("watch-edit", args=[self.legacy_entry.pk])).context["form"]["status"].value(), "planned")

    def test_jwt_and_owner_scoping(self):
        history_url = "/api/watch-history/"
        private_url = f"{history_url}{self.legacy_entry.pk}/"
        self.assertEqual(self.client.get(history_url).status_code, 401)
        self.assertEqual(self.client.get("/api/users/").status_code, 401)
        token = self.client.post(reverse("token_obtain_pair"), {"username": "owner", "password": "deep-test-password!"})
        self.assertEqual(token.status_code, 200)
        headers = {"HTTP_AUTHORIZATION": f"Bearer {token.json()['access']}"}
        self.assertEqual(self.client.get(history_url, **headers).json(), [])
        self.assertEqual(self.client.delete(private_url, **headers).status_code, 404)
        result = self.client.post(history_url, {
            "user": self.other.pk, "title": "New via API", "service_name": "Sample Plus",
            "watched_at": timezone.now().isoformat(), "status": "planned",
        }, **headers)
        self.assertEqual(result.status_code, 201)
        self.assertEqual(result.json()["user"], self.owner.pk)
        self.assertTrue(result.json()["watch_later"])
        self.assertEqual(self.client.post(reverse("token_refresh"), {"refresh": token.json()["refresh"]}).status_code, 200)

    def test_discovery_modes_with_unavailable_provider(self):
        self.client.force_login(self.owner)
        Preferences.objects.create(user=self.owner, genres="Sci-fi", region="US")
        mode_titles = []
        for mode in ("exact", "slight", "broad"):
            response = self.client.get(reverse("discover"), {"mode": mode})
            self.assertContains(response, "Availability unknown (US)")
            self.assertContains(response, "Demo catalog")
            mode_titles.append(set(item["title"] for item in response.context["titles"]))
        self.assertTrue(all(mode_titles))
        self.assertEqual(len(set(map(frozenset, mode_titles))), 3)

    def test_subscriptions_currencies_and_renewals(self):
        self.client.force_login(self.owner)
        add = reverse("subscription-add")
        today = timezone.localdate()
        tomorrow = today + timedelta(days=1)
        for service, price, cadence, currency in (
            ("Sample Plus", "10", "monthly", "USD"), ("Cinema", "120", "annual", "USD"),
            ("Nord", "9", "monthly", "CAD"), ("Unknown", "", "annual", "USD"),
        ):
            fields = {"service": service, "plan": "Basic", "price": price, "cadence": cadence, "currency": currency, "renewal": tomorrow.isoformat()}
            self.assertRedirects(self.client.post(add, fields), reverse("subscriptions"))
        Subscription.objects.create(user=self.other, service="Private service", cadence="monthly", renewal=today)
        response = self.client.get(reverse("subscriptions"))
        self.assertContains(response, "20.00 / month · 240.00 / year")
        self.assertContains(response, "9.00 / month · 108.00 / year")
        self.assertContains(response, "1 subscription with an unknown price excluded.")
        self.assertNotContains(response, "Private service")
        self.assertEqual(len(response.context["renewals"]), 4)
        nord = Subscription.objects.get(service="Nord")
        delete = reverse("subscription-delete", args=[nord.pk])
        self.assertEqual(self.client.get(delete).status_code, 405)
        self.assertRedirects(self.client.post(delete), reverse("subscriptions"))
        self.assertFalse(Subscription.objects.filter(pk=nord.pk).exists())
