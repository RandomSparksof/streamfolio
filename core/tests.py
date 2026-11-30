from datetime import timedelta
from io import StringIO
from urllib.parse import urlsplit
from unittest.mock import patch

from django.core import mail
from django.core.management import call_command

from django.test import TestCase, override_settings
from django.urls import reverse
from django.utils import timezone

from .beta import invite_digest
from .models import BetaFeedback, BetaInvite, BetaVisit, Preferences, Subscription, User, WatchHistory


class MVPTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.owner = User.objects.create_user("owner", "owner@example.test", "deep-test-password!")
        cls.other = User.objects.create_user("other", "other@example.test", "second-test-password!")
        cls.legacy_entry = WatchHistory.objects.create(
            user=cls.other, title="Private old record", service_name="Sample Plus",
            notes="Private owner note", watch_later=True, watched_at=timezone.now(),
        )

    @override_settings(BETA_INVITE_ONLY=False)
    def test_public_home_and_signup(self):
        page = self.client.get(reverse("home"))
        self.assertContains(page, "Watch the signup walkthrough")
        self.assertContains(page, reverse("signup"))
        self.assertNotContains(page, "Private old record")
        self.assertRedirects(
            self.client.get(reverse("overview")), "/login/?next=/dashboard/",
        )
        result = self.client.post(reverse("signup"), {
            "username": "newviewer", "email": "new@example.test",
            "password1": "New-viewer-password-55", "password2": "New-viewer-password-55",
        })
        self.assertRedirects(result, reverse("streaming-services"))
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


@override_settings(BETA_INVITE_ONLY=True)
class BetaTests(TestCase):
    email = "viewer@example.test"
    password = "New-viewer-password-55"

    def issue_invite(self):
        result = StringIO()
        call_command("create_beta_invite", self.email, stdout=result)
        return result.getvalue().strip()

    def signup(self, code, **overrides):
        fields = {
            "username": "newviewer", "email": self.email, "invite_code": code,
            "password1": self.password, "password2": self.password,
        }
        fields.update(overrides)
        return self.client.post(reverse("signup"), fields)

    def test_signup_requires_valid_unspent_invite_for_email(self):
        code = self.issue_invite()
        self.assertContains(self.signup("wrong"), "This code is invalid")
        self.assertContains(self.signup(code, email="someone@example.test"), "This code is invalid")
        self.assertRedirects(self.signup(code), reverse("streaming-services"))
        record = BetaInvite.objects.get(code_hash=invite_digest(code))
        self.assertEqual(record.redeemed_by.email, self.email)
        self.assertContains(self.client.get(reverse("overview")), "Set up your streaming overview")
        self.assertNotContains(self.client.get(reverse("overview")), 'href="/dashboard/discover/"')
        self.client.logout()
        user = record.redeemed_by
        user.email = "changed@example.test"
        user.save()
        self.assertContains(self.signup(code, username="another"), "This code is invalid")
        second_code = self.issue_invite()
        BetaInvite.objects.filter(code_hash=invite_digest(second_code)).update(expires_at=timezone.now())
        self.assertContains(self.signup(second_code, username="another"), "This code is invalid")
        self.assertIn(self.client.post("/api/users/", {
            "username": "bypass", "email": "bypass@example.test", "password": "different-strong-password",
        }).status_code, {401, 403})
        self.assertFalse(User.objects.filter(username="bypass").exists())

    @override_settings(EMAIL_HOST="test.invalid", EMAIL_BACKEND="django.core.mail.backends.locmem.EmailBackend")
    def test_recovery_changes_password_via_email(self):
        self.assertRedirects(self.signup(self.issue_invite()), reverse("streaming-services"))
        self.client.logout()
        self.assertRedirects(
            self.client.post(reverse("password_reset"), {"email": self.email}),
            reverse("password_reset_done"),
        )
        self.assertEqual(len(mail.outbox), 1)
        link = next(line for line in mail.outbox[0].body.splitlines() if line.startswith("http"))
        response = self.client.get(urlsplit(link).path, follow=True)
        self.assertContains(response, "Choose a new password")
        new_password = "Recovered-password-442!"
        result = self.client.post(response.request["PATH_INFO"], {"new_password1": new_password, "new_password2": new_password})
        self.assertRedirects(result, reverse("password_reset_complete"))
        self.assertFalse(self.client.login(username="newviewer", password=self.password))
        self.assertTrue(self.client.login(username="newviewer", password=new_password))

    @override_settings(EMAIL_HOST="", RESEND_API_KEY="", SUPPORT_EMAIL="support@example.test")
    def test_unconfigured_beta_does_not_claim_to_send_recovery_email(self):
        self.assertContains(self.client.get(reverse("password_reset")), "Contact beta support", status_code=503)

    def test_report_and_account_deletion(self):
        self.assertRedirects(self.signup(self.issue_invite()), reverse("streaming-services"))
        user = User.objects.get(email=self.email)
        for service in ("One", "Two"):
            Subscription.objects.create(service=service, user=user, cadence="monthly")
        self.client.get(reverse("overview"))
        BetaVisit.objects.create(user=user, day=timezone.localdate() + timedelta(days=1))
        self.client.post(reverse("beta-feedback"), {"changed_renewal": "yes"})
        result = StringIO()
        call_command("beta_report", stdout=result)
        self.assertIn("Activated (2+ subscriptions) 1", result.getvalue())
        self.assertIn("Returned on days 1–7 1", result.getvalue())
        self.assertIn("Reported a renewal decision change 1", result.getvalue())
        self.assertContains(self.client.post(reverse("account-delete"), {"password": "wrong"}), "The password is incorrect.")
        self.assertRedirects(self.client.post(reverse("account-delete"), {"password": self.password}), reverse("home"))
        for model in (User, Subscription, BetaFeedback, BetaVisit, BetaInvite):
            self.assertFalse(model.objects.exists(), model.__name__)


    @override_settings(
        EMAIL_HOST="", RESEND_API_KEY="mock-key",
        EMAIL_BACKEND="core.email_backend.ResendEmailBackend",
        DEFAULT_FROM_EMAIL="StreamFolio <support@example.test>",
    )
    @patch("core.email_backend.requests.post")
    def test_recovery_dispatches_through_https_backend(self, post):
        post.return_value.status_code = 200
        self.assertRedirects(self.signup(self.issue_invite()), reverse("streaming-services"))
        self.client.logout()
        self.assertRedirects(
            self.client.post(reverse("password_reset"), {"email": self.email}),
            reverse("password_reset_done"),
        )
        endpoint = post.call_args.args[0]
        payload = post.call_args.kwargs["json"]
        self.assertEqual(endpoint, "https://api.resend.com/emails")
        self.assertEqual(payload["to"], [self.email])
        self.assertIn("/password/reset/", payload["text"])

    def test_streaming_setup_drops_paste_and_upload(self):
        self.assertRedirects(self.signup(self.issue_invite()), reverse("streaming-services"))
        page = self.client.get(reverse("streaming-services"))
        self.assertContains(page, "Open Netflix")
        self.assertContains(page, "Account linking is still in development.")
        self.assertNotContains(page, 'name="history_text"')
        self.assertNotContains(page, 'name="history_file"')
        self.assertEqual(self.client.post(reverse("streaming-services"), {"history_text": "old workflow"}).status_code, 405)
